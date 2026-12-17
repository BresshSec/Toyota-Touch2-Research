"""Local-only theme experiment. See python3 theme.py --help."""
import argparse
import io
import json
import os
import re
import runpy
import sys
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("kwi",type=Path)
parser.add_argument("--theme",type=Path,help="Local JSON settings (default: preview/theme/theme.json)")
parser.add_argument("--play",action="store_true",help="Run the themed QEMU player after the preview")
args = parser.parse_args()
out = Path("preview/theme")
out.mkdir(parents=True,exist_ok=True)
default = dict(title="Bluetooth",browse="Sfoglia",accent="#86DBFF",shade=32,
               background="night",wallpaper="",scale=100)
config = args.theme or out/"theme.json"
if not args.theme and not config.exists():
    config.write_text(json.dumps(default,indent=2),encoding="utf-8")
try:
    custom = json.loads(config.read_text(encoding="utf-8-sig"))
except (json.JSONDecodeError, UnicodeDecodeError) as exc:
    if args.theme:
        sys.exit(f"{config}: invalid JSON or encoding ({exc}). File unchanged.")
    # Keep the exact original bytes, including any invalid encoding.
    import shutil
    import time
    backup = config.with_name(f"theme.invalid-{time.time_ns()}.json")
    try:
        with config.open("rb") as src, backup.open("xb") as dst:
            shutil.copyfileobj(src, dst)
        config.write_text(json.dumps(default, indent=2), encoding="utf-8")
    except OSError as err:
        sys.exit(f"Could not restore theme: {err}")
    print(f"Invalid theme ({exc}). Original saved to {backup}. Using defaults.", file=sys.stderr)
    custom = {}
except OSError as exc:
    sys.exit(f"Cannot read theme: {exc}")
if not isinstance(custom,dict) or set(custom)-set(default):
    sys.exit("Unknown theme fields. See preview/theme/theme.json")
theme = {**default,**custom}
if not all(isinstance(theme[k],str) for k in ("title","browse","accent","background","wallpaper")):
    sys.exit("Invalid text values")
if not re.fullmatch("#[0-9a-fA-F]{6}",theme["accent"]):
    sys.exit("Expected #RRGGBB")
for k,lo,hi in (("scale",70,130),("shade",0,90)):
    if type(theme[k])!=int or not lo<=theme[k]<=hi:
        sys.exit(f"{k} must be {lo}..{hi}")
if theme["background"] not in ("night","original","solid"):
    sys.exit("background: night, original or solid")
for k in ("title","browse"):
    if not theme[k].isprintable() or not 1<=len(theme[k])<=40:
        sys.exit(f"Invalid {k}")

def read_local():
    previous = Path.cwd()
    argv = sys.argv
    source = str(args.kwi.resolve())
    script = str(Path(__file__).resolve().with_name("layout.py"))
    with tempfile.TemporaryDirectory() as work:
        try:
            sys.argv = [script,source]
            os.chdir(work)
            data = runpy.run_path(script)
            return data["images"],data["rows"]
        finally:
            os.chdir(previous)
            sys.argv = argv

images,rows = read_local()
group="1_61"
def font(size):
    for name in ("DejaVuSansCondensed.ttf","DejaVuSans.ttf","arial.ttf"):
        try:
            return ImageFont.truetype(name,size)
        except OSError:
            pass
    return ImageFont.load_default()


def render(active):
    accent = theme["accent"] if active else "white"
    def asset(key):
        im=Image.open(io.BytesIO(images[group,key])).convert("RGBA")
        if active and key.startswith(("CmG","CmJ")):
            colored=ImageOps.colorize(im.convert("L"),"#0b1124",accent).convert("RGBA")
            colored.putalpha(im.getchannel("A"))
            return colored
        return im
    canvas=asset("CmB02.png").resize((800,480))
    if active:
        if theme["wallpaper"]:
            with Image.open(config.parent/theme["wallpaper"],formats=["PNG","JPEG"]) as pic:
                canvas=ImageOps.fit(ImageOps.exif_transpose(pic).convert("RGBA"),canvas.size)
        elif theme["background"]=="solid":
            canvas=Image.new("RGBA",canvas.size,"#11192a")
        elif theme["background"]=="night":
            canvas=ImageOps.colorize(canvas.convert("L"),"#080c19",accent).convert("RGBA")
        canvas=Image.blend(canvas,Image.new("RGBA",canvas.size,"black"),theme["shade"]/100)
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
    def caption(text,xy,size,limit,anchor):
        size=int(size*theme["scale"]/100) if active else size
        while draw.textlength(text,font=font(size))>limit and size>10:
            size-=1
        if draw.textlength(text,font=font(size))>limit:
            sys.exit("Caption too wide")
        draw.text(xy,text,font=font(size),anchor=anchor,fill=accent)
    caption(theme["title"] if active else "Bluetooth",(75,26),32,680,"la")
    caption(theme["browse"] if active else "Sfoglia",(505,429),30,375,"mm")
    return canvas.convert("RGB")

base,styled=render(False),render(True)
compare=Image.new("RGB",(1600,480))
compare.paste(base,(0,0))
compare.paste(styled,(800,0))
compare.save(out/"comparison.png")
styled.save(out/"custom.png")
print("Left: reconstructed default | Right: custom")
print(out/"comparison.png",config)
if args.play:
    import arm_player
    with tempfile.TemporaryDirectory() as folder:
        command=arm_player.build(folder)
        arm_player.selftest(command,styled.tobytes())
        arm_player.window(command,styled)
