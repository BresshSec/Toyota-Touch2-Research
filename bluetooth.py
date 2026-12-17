"""Local photo-based Bluetooth mock-up. Run with the same argument as layout.py."""
import io
import runpy
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

context = runpy.run_path(str(Path(__file__).with_name("layout.py")))
images, rows, root = (context[k] for k in ("images","rows","root"))
def font(size):
    for name in ("DejaVuSansCondensed.ttf","DejaVuSans.ttf","arial.ttf"):
        try:
            return ImageFont.truetype(name,size)
        except OSError:
            pass
    return ImageFont.load_default()

for group in ("1_61","1"):
    def asset(key):
        return Image.open(io.BytesIO(images[group,key])).convert("RGBA")
    canvas = asset("CmB02.png").resize((800,480))
    for node,key,x,y,w,h in reversed(rows):
        if any(s in node for s in ("Foot_Btn_03_B","PrgBT_Bar","Media_Prg_","Info_A","BigImg")):
            continue
        if "Ctrl_Icn" in node and ("61inc" in node)!=group.endswith("_61"):
            continue
        if "Info_C_02" in node:
            key="CmJ49_04_Nm.png"
        if "Info_C_03" in node:
            key="CmJ49_03_Nm.png"
        if key=="CmG01.png":
            key="CmG02.png"
        if key=="CmI25_Nm.png":
            continue
        canvas.alpha_composite(asset(key).resize((w,h)),(x,y))
    def icon(key,x,y,size):
        im=asset(key)
        im=im.crop(im.getbbox())
        im.thumbnail(size)
        canvas.alpha_composite(im,(x,y))
    icon("CmG07.png",24,24,(38,47))
    icon("CmJ44_Nm.png",736,411,(48,35))
    icon("CmJ67_Nm.png",24,412,(54,35))
    draw=ImageDraw.Draw(canvas)
    draw.text((75,26),"Bluetooth",font=font(32),fill="white")
    draw.text((505,429),"Sfoglia",font=font(30),anchor="mm",fill="white")
    path=root/("bluetooth-"+group+".png")
    canvas.convert("RGB").save(path)
    print(path)
