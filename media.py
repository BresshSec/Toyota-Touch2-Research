"""Read-only XE3953 media resource index. Requires recover.py and Pillow."""
import csv
import hashlib
import io
import re
import sys
import tarfile
import zlib
from pathlib import Path
from PIL import Image, ImageDraw
from recover import SHA, SIG

if len(sys.argv) != 2:
    sys.exit("Usage: python3 media.py FILE.kwi")
blob = Path(sys.argv[1]).read_bytes()
if hashlib.sha256(blob).hexdigest() != SHA:
    sys.exit("Unexpected sample SHA-256")
root = Path("preview/media")
root.mkdir(parents=True, exist_ok=True)
rows = []
images = {}
refs = []
for hit in re.finditer(b'\x1f\x8b\x08', blob):
    try:
        stream = zlib.decompressobj(31)
        buf = stream.decompress(memoryview(blob)[hit.start():], 160000000)
    except zlib.error:
        continue
    if not stream.eof or buf[257:262] != b'ustar' or b'Main_Media.mui' not in buf:
        continue
    with tarfile.open(fileobj=io.BytesIO(buf), mode='r:') as archive:
        for entry in archive:
            if not entry.isfile():
                continue
            name = Path(entry.name).name
            if name != "Main_Media.mui" and not name.endswith(".mra"):
                continue
            data = buf[entry.offset_data:entry.offset_data+entry.size]
            if name == "Main_Media.mui":
                refs = list(dict.fromkeys(x.decode() for x in re.findall(rb'Cm[\w-]+\.png', data)))
                continue
            group = Path(entry.name).parent.name
            for m in re.finditer(rb'([\w.-]{1,80}\.png)(....)' + SIG, data, re.S | re.I):
                key = m[1].decode()
                start = m.end()-8
                png = data[start:start+int.from_bytes(m[2],"little")]
                with Image.open(io.BytesIO(png)) as im:
                    im.verify()
                digest = hashlib.sha256(png).hexdigest()
                images[digest] = png
                rows.append((group,name,key,digest))
if not refs or not rows:
    sys.exit("Media resources not found")
with (root/"assets.csv").open("w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["group","archive","name","sha256","in_Main_Media"])
    for row in sorted(rows):
        writer.writerow((*row,int(row[2] in refs)))
groups = sorted({g for g,_,key,_ in rows if key in refs})
lookup = {(g,key):digest for g,_,key,digest in rows}
sheet = Image.new("RGB",(200+220*len(groups),48+100*len(refs)),"#111827")
draw = ImageDraw.Draw(sheet)
for col,g in enumerate(groups):
    draw.text((210+220*col,15),"MC / "+g,fill="#70dcff")
for i,key in enumerate(refs):
    y = 48+100*i
    draw.text((10,y+35),key,fill="white")
    for col,g in enumerate(groups):
        x = 200+220*col
        draw.rectangle((x,y,x+215,y+95),fill="#2c374b")
        digest = lookup.get((g,key))
        if not digest:
            draw.text((x+10,y+35),"--",fill="white")
            continue
        im = Image.open(io.BytesIO(images[digest])).convert("RGBA")
        draw.text((x+6,y+77),f"{im.width} x {im.height}   {digest[:8]}",fill="#bad4ed")
        im.thumbnail((210,72))
        sheet.paste(im,(x+(215-im.width)//2,y+(74-im.height)//2),im)
sheet.save(root/"comparison.png")
print(len(rows),"PNG records,",len(images),"unique hashes")
print(len(refs),"PNG names referenced in Main_Media.mui")
for g in groups:
    print(g,sum((g,key) in lookup for key in refs),"matches")
print(root/"comparison.png")
