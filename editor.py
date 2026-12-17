"""Build a local 800x480 theme editor from the XE3953 graphics. Requires recover.py."""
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
    sys.exit("Usage: python3 editor.py FILE.kwi")
blob = Path(sys.argv[1]).read_bytes()
if hashlib.sha256(blob).hexdigest() != SHA:
    sys.exit("Unexpected sample SHA-256")
root = Path("preview/editor")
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
                rows.append((group,key,hashlib.sha256(png).hexdigest()))
                images[rows[-1][2]] = png


import json
if len(images)!=1610:
    sys.exit("Unexpected catalog size")
import base64
pictures={k:"data:image/png;base64,"+base64.b64encode(v).decode("ascii") for k,v in images.items()}
catalog={}
for group,key,digest in sorted(rows):
    catalog.setdefault(digest,[]).append([group,key])
html=Path(__file__).with_name("editor.html").read_text(encoding="utf-8")
(root/"index.html").write_text(html.replace("/*IMAGES*/{}",json.dumps(pictures)).replace("/*CATALOG*/{}",json.dumps(catalog).replace("<",r"\u003c")),encoding="utf-8")
print(len(rows),"references |",len(images),"unique PNGs")
print(root/"index.html")
