"""Inventory UI sources and direct ELF dependencies. No extraction or execution."""
import argparse
import collections
import hashlib
import io
import re
import struct
import tarfile
import zlib
from pathlib import Path

SHA = "a86c051f94c4f2d71f0703ff6612207719b9b220af717fd9385011490adcde86"


def needed(data):
    if data[:6] != b"\x7fELF\x01\x01":
        raise ValueError("Expected little-endian ELF32")
    offset = struct.unpack_from("<I", data, 32)[0]
    size, count = struct.unpack_from("<HH", data, 46)
    sections = [struct.unpack_from("<10I", data, offset + i*size) for i in range(count)]
    dynamic = next((s for s in sections if s[1] == 6), None)
    if not dynamic:
        return None
    strings = sections[dynamic[6]]
    names = []
    for pos in range(dynamic[4], dynamic[4]+dynamic[5], 8):
        tag, value = struct.unpack_from("<II", data, pos)
        if tag == 1:
            names.append(data[strings[4]+value:strings[4]+strings[5]].split(b"\0", 1)[0].decode())
    return names


def inventory(blob):
    for hit in re.finditer(b"\x1f\x8b\x08", blob):
        stream = zlib.decompressobj(31)
        try:
            buf = stream.decompress(memoryview(blob)[hit.start():], 160000000)
        except zlib.error:
            continue
        if not stream.eof or buf[257:262] != b"ustar":
            continue
        with tarfile.open(fileobj=io.BytesIO(buf), mode="r:") as archive:
            for entry in archive:
                if entry.isfile():
                    yield entry.name, buf, entry


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("firmware", type=Path)
    parser.add_argument("--sources", type=Path, help="directory with inventory_*.txt")
    args = parser.parse_args()
    blob = args.firmware.read_bytes()
    if hashlib.sha256(blob).hexdigest() != SHA:
        raise SystemExit("Unexpected firmware SHA-256")
    print("XE3953 SHA-256 OK")
    counts = collections.Counter()
    names = set()
    for path, buf, entry in inventory(blob):
        p = Path(path)
        names.add(p.name)
        counts[p.suffix.lower()] += 1
        if p.name == "PROC_HMI":
            data = buf[entry.offset_data:entry.offset_data+entry.size]
            print(path, len(data), "bytes", "ELF e_machine", int.from_bytes(data[18:20], "little"))
            deps = needed(data)
            print("Direct DT_NEEDED:", ", ".join(deps) if deps is not None else "unavailable")
    print("Regular entries in recognized archives:", sum(counts.values()))
    print("Selected extensions:", " ".join(f"{e}={counts[e]}" for e in
          ".c .cc .cpp .cxx .h .hpp .qml .ui .mui .mra .so .ko .gz".split()))
    print("Graphics libraries:", sorted(n for n in names if n.startswith(("libEGL.", "libGLESv2.", "libgtk-"))))
    if args.sources:
        inventories = sorted(args.sources.glob("inventory_*.txt"))
        if not inventories:
            raise SystemExit("No inventory_*.txt found")
        for file in inventories:
            lines = file.read_text(errors="replace").splitlines()
            print(file.name, len(lines), "paths")
            for pattern in ("proc_hmi", "main_media", "screen_graphics.h", "screen_overlay.h", "screen_display.h"):
                matches = [line for line in lines if pattern in line.lower()]
                print(pattern, len(matches), matches[:2])
    print("Scope: top-level paths only. Nested packages and runtime library loading not assessed.")


if __name__ == "__main__":
    main()
