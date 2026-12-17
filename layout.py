"""Read-only XE3953 media layout hypothesis. Requires recover.py and Pillow."""
import csv
import struct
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
    sys.exit("Usage: python3 layout.py FILE.kwi")
blob = Path(sys.argv[1]).read_bytes()
if hashlib.sha256(blob).hexdigest() != SHA:
    sys.exit("Unexpected sample SHA-256")
root = Path("preview/layout")
root.mkdir(parents=True, exist_ok=True)
rows = []
images = {}
mui = None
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
                mui = data
                continue
            group = Path(entry.name).parent.name
            for m in re.finditer(rb'([\w.-]{1,80}\.png)(....)' + SIG, data, re.S | re.I):
                key = m[1].decode()
                start = m.end()-8
                png = data[start:start+int.from_bytes(m[2],"little")]
                images[group,key] = png

if mui is None:
    sys.exit("Main_Media.mui not found")
# Empirical local coordinates, assuming an 800x480 canvas centered at (0,0).
for match in re.finditer(rb'Cm[\w-]+\.png', mui):
    p = match.start()
    j = mui.rfind(b'Cm', 0, p)
    length = struct.unpack_from('<I', mui, j-4)[0]
    if j + length != p-32:
        raise ValueError("Unexpected node structure")
    node = mui[j:j+length].decode()
    dx,dy = struct.unpack_from('<ii', mui, p-32)
    w,h = struct.unpack_from('<ii', mui, match.end()+20)
    rows.append((node, match[0].decode(), 400+dx, 240-dy, w, h))
with (root/'nodes.csv').open('w', newline='', encoding='utf8') as f:
    csv.writer(f).writerows([('node','resource','x_est','y_est','width','height'),*rows])
print(len(rows),"placements /",len(set(r[1] for r in rows)),"unique names")
for group in ('1','1_61','3','3_61'):
    sheet = Image.new("RGB",(800,786),"#111827")
    draw = ImageDraw.Draw(sheet)
    draw.text((10,12),f"MC/{group}   |   Main_Media   |   800 x 480   |   Static approximation",fill="#93dcff")
    for mode in ('A','B'):
        canvas = Image.new("RGBA",(800,480),"#243248")
        bg = images.get((group,'CmB02.png'))
        if bg:
            canvas.alpha_composite(Image.open(io.BytesIO(bg)).convert('RGBA').resize(canvas.size))
        for node,key,x,y,w,h in reversed(rows):
            if 'Foot_Btn_03_' in node and 'Foot_Btn_03_'+mode not in node:
                continue
            if 'Ctrl_Icn' in node and ('61inc' in node)!=group.endswith('_61'):
                continue
            if 'PrgBT_Bar' in node or 'Media_Prg_' in node or 'Info_A' in node or 'BigImg' in node:
                continue
            with Image.open(io.BytesIO(images[group,key])) as im:
                canvas.alpha_composite(im.convert('RGBA').resize((w,h)),(x,y))
        if mode=='A':
            sheet.paste(canvas,(0,36))
        top=550 if mode=='A' else 670
        draw.text((10,top),f"Foot_Btn_03_{mode}   |   y=395",fill="#93dcff")
        sheet.paste(canvas.crop((0,395,800,480)),(0,top+20))
    sheet.save(root/(group+'.png'))
print("Static layers only. Text, runtime icons, visibility and transforms are not resolved.")
print(root/'1.png')
