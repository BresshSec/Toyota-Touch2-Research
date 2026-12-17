"""Read-only preview of CRC-checked PNG prefixes in XE3953."""
import hashlib
import io
import re
import struct
import sys
import zlib
from pathlib import Path
from PIL import Image, ImageDraw

def chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

sig = b"\x89PNG\r\n\x1a\n"
b = Path(sys.argv[1]).read_bytes()
digest = hashlib.sha256(b).hexdigest()
print("XE3953  /  PNG preview  /  read only\nSHA256", digest)
if digest != "a86c051f94c4f2d71f0703ff6612207719b9b220af717fd9385011490adcde86":
    sys.exit("Different input. This script only handles the documented sample.")
out = Path("preview")
out.mkdir(exist_ok=True)
sheet = Image.new("RGB", (850, 620), "#111827")
draw = ImageDraw.Draw(sheet)
print(" ID   Size      Rows    CRC stop   RGB SHA256 prefix")
for i, m in enumerate(re.finditer(sig, b), 1):
    p = m.end()
    w, h = struct.unpack(">II", b[p+8:p+16])
    assert b[p+16:p+21] == bytes([8,3,0,0,0])
    raw = b""
    z = zlib.decompressobj()
    while True:
        n = int.from_bytes(b[p:p+4], "big")
        tag = b[p+4:p+8]
        end = p+8+n
        data = b[p+8:end]
        if zlib.crc32(tag+data) != int.from_bytes(b[end:end+4], "big"):
            break
        if tag == b"PLTE":
            palette = data
        if tag == b"IDAT":
            raw += z.decompress(data)
        p = end+4
    rows = len(raw)//(w+1)
    key = "-"
    if rows:
        ihdr = struct.pack(">IIBBBBB",w,rows,8,3,0,0,0)
        png = (sig + chunk(b"IHDR",ihdr) + chunk(b"PLTE",palette)
               + chunk(b"IDAT",zlib.compress(raw[:rows*(w+1)])) + chunk(b"IEND",b""))
        rgb = Image.open(io.BytesIO(png)).convert("RGB")
        key = hashlib.sha256(rgb.tobytes()).hexdigest()[:16]
        rgb.save(out/f"crop-{i:02}.png")
        if i in (1,3,4):
            y = {1:12,3:195,4:330}[i]
            draw.text((20,y), f"PNG {i:02}    {w} x {rows} / {h} rows",fill="#72e5df")
            sheet.paste(rgb,(20,y+20))
    print(f" {i:02}   {w}x{h}   {rows:3}     {tag.decode()}       {key}")
sheet.crop((0,0,850,550)).save(out/"overview.png")
