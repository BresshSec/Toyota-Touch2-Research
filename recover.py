"""Read-only, sample-specific PNG recovery for XE3953."""
import hashlib
import io
import re
import sys
import zlib
from pathlib import Path
from PIL import Image, ImageDraw

SIG = b"\x89PNG\r\n\x1a\n"
SHA = "a86c051f94c4f2d71f0703ff6612207719b9b220af717fd9385011490adcde86"


def recover(blob, pos):
    # Restart at the preceding byte-aligned DEFLATE stored block.
    for i in range(pos-5, pos-65542, -1):
        if blob[i] != 0:
            continue
        size = int.from_bytes(blob[i+1:i+3], "little")
        inv = int.from_bytes(blob[i+3:i+5], "little")
        if size ^ inv == 65535 and i+5+size >= pos+8:
            break
    else:
        raise ValueError("No matching stored block")
    stream = zlib.decompressobj(-15)
    raw = stream.decompress(blob[i:i+600000], 1500000)
    start = pos-i-5
    if not raw.startswith(SIG, start):
        raise ValueError("Signature mismatch")
    p = start+8
    while p+12 <= len(raw):
        n = int.from_bytes(raw[p:p+4], "big")
        end = p+8+n
        tag = raw[p+4:p+8]
        if end+4 > len(raw) or zlib.crc32(raw[p+4:end]) != int.from_bytes(raw[end:end+4], "big"):
            raise ValueError(f"Invalid chunk {tag!r}")
        p = end+4
        if tag == b"IEND" and n == 0:
            return raw[start:p]
    raise ValueError("Missing IEND")


def main():
    if len(sys.argv) != 2:
        sys.exit("Usage: python3 recover.py FILE.kwi")
    blob = Path(sys.argv[1]).read_bytes()
    if hashlib.sha256(blob).hexdigest() != SHA:
        sys.exit("Unexpected sample SHA-256")
    out = Path("preview/full")
    out.mkdir(parents=True, exist_ok=True)
    sheet = Image.new("RGB", (840, 840), "#101827")
    draw = ImageDraw.Draw(sheet)
    seen = {}
    print("XE3953  |  SHA-256 OK  |  read only")
    print("ID   Size      CRC    PNG bytes   RGBA SHA-256 prefix   Same pixels")
    for idx, match in enumerate(re.finditer(SIG, blob), 1):
        png = recover(blob, match.start())
        with Image.open(io.BytesIO(png)) as check:
            check.verify()
        im = Image.open(io.BytesIO(png)).convert("RGBA")
        key = (im.size, hashlib.sha256(im.tobytes()).hexdigest())
        label = f"{idx:02}"
        print(f"{label}   {im.width}x{im.height}   OK     {len(png):6}      {key[1][:16]}      {seen.get(key,'-')}")
        (out/f"image-{label}.png").write_bytes(png)
        if key not in seen:
            x, y = len(seen)%2*420+10, len(seen)//2*280+10
            draw.text((x,y), f"PNG {label}   {im.width} x {im.height}", fill="#72e5df")
            im.thumbnail((400,240))
            sheet.paste(im,(x,y+20),im)
            seen[key] = label
    print(f"{len(seen)} distinct images")
    sheet.save(out/"overview.png")


if __name__ == "__main__":
    main()
