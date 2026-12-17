"""Read-only inventory of named PNG resources near the XE3953 preview images."""
import csv
import hashlib
import io
import re
import sys
import zlib
from pathlib import Path
from PIL import Image, ImageDraw
from recover import SIG, SHA


def windows(blob):
    for hit in re.finditer(SIG, blob):
        pos = hit.start()
        for i in range(pos-5, pos-65542, -1):
            if blob[i]:
                continue
            n = int.from_bytes(blob[i+1:i+3], 'little')
            if n + int.from_bytes(blob[i+3:i+5], 'little') == 65535 and i+5+n >= pos+8:
                break
        else:
            continue
        stream = zlib.decompressobj(-15)
        buf = bytearray()
        for j in range(i, min(i+8000000, len(blob)), 16384):
            try:
                buf.extend(stream.decompress(blob[j:j+16384], 16000000-len(buf)))
            except zlib.error:
                break
            if stream.eof or len(buf) >= 16000000:
                break
        yield bytes(buf)


def main():
    if len(sys.argv) != 2:
        sys.exit("Usage: python3 inventory.py FILE.kwi")
    blob = Path(sys.argv[1]).read_bytes()
    if hashlib.sha256(blob).hexdigest() != SHA:
        sys.exit("Unexpected sample SHA-256")
    out = Path("preview/catalog")
    out.mkdir(parents=True, exist_ok=True)
    records = set()
    for data in windows(blob):
        for m in re.finditer(rb'([\w.-]{1,80}\.png)(....)' + SIG, data, re.S | re.I):
            name = m[1].decode("ascii")
            start = m.end()-8
            size = int.from_bytes(m[2], "little")
            png = data[start:start+size]
            if len(png) != size or not png.endswith(b'IEND\xaeB\x60\x82'):
                continue
            digest = hashlib.sha256(png).hexdigest()
            try:
                with Image.open(io.BytesIO(png)) as im:
                    w,h = im.size
                    im.verify()
                with Image.open(io.BytesIO(png)) as im:
                    im.load()
            except (OSError, ValueError, SyntaxError):
                continue
            records.add((name,w,h,digest))
            path = out/(digest+'.png')
            if not path.exists():
                path.write_bytes(png)
    with (out/'inventory.csv').open('w',newline='',encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['name','width','height','sha256'])
        writer.writerows(sorted(records))
    print('Named variants:',len(records))
    print('Unique names:',len({x[0] for x in records}))
    print('Unique PNG files:',len({x[3] for x in records}))
    print('Files up to 128x128:',len({s for _,w,h,s in records if max(w,h)<=128}))
    print(out/'inventory.csv')
    small = {}
    for name,w,h,digest in sorted(records):
        if max(w,h)<=128:
            small.setdefault(digest,name)
    if small:
        grid = Image.new("RGB",(1200,100*((len(small)+9)//10)),"#273346")
        draw = ImageDraw.Draw(grid)
        for k,(digest,name) in enumerate(small.items()):
            x,y = k%10*120,k//10*100
            with Image.open(out/(digest+'.png')) as im:
                icon = im.convert("RGBA")
            icon.thumbnail((110,70))
            grid.paste(icon,(x+(120-icon.width)//2,y+(76-icon.height)//2),icon)
            draw.text((x+4,y+77),name[:-4],fill="white")
        grid.save(out/'small.png')


if __name__ == '__main__':
    main()
