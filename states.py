"""Build a local comparison page from the inventory.py output."""
import csv
import hashlib
import re
from collections import defaultdict
from pathlib import Path
from PIL import Image, ImageStat

root = Path("preview/catalog")
states = ("Nm", "Pu", "Sl", "Td")
groups = defaultdict(lambda: defaultdict(list))
with (root/"inventory.csv").open(encoding="utf-8", newline="") as src:
    for row in csv.DictReader(src):
        match = re.fullmatch(r"([A-Za-z0-9_-]+)(Nm|Pu|Sl|Td)\.png", row["name"])
        if not match:
            continue
        base, state = match.groups()
        digest = row["sha256"]
        if not re.fullmatch("[0-9a-f]{64}", digest):
            raise ValueError("Invalid digest")
        path = root/(digest+".png")
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Hash mismatch: {path}")
        with Image.open(path) as src_image:
            im = src_image.convert("RGBA")
            alpha = ImageStat.Stat(im.getchannel("A")).mean[0]
            rgb = Image.new("RGB", im.size, "black")
            rgb.paste(im, mask=im.getchannel("A"))
            light = ImageStat.Stat(rgb.convert("L")).mean[0]
            groups[base][state].append((digest, im.width, im.height, alpha, light))

page = ["""<!doctype html><html lang="it"><meta charset="utf-8">
<title>XE3953 | Varianti grafiche</title>
<style>
body{background:#101622;color:#e5efff;font:15px system-ui;margin:0 auto;max-width:1600px;padding:0 2vw 5vh}
header{position:sticky;top:0;background:#101622;padding:14px 0}
h1{font-size:21px;margin:0 0 10px}small{color:#afc3df}
input,button{background:#233450;color:white;padding:9px;border:1px solid #536682;border-radius:6px;margin:3px}
section,.cols{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}
.cols{color:#84dafa;text-align:center;padding-top:12px}
article{border-top:1px solid #374256;padding-bottom:15px}
div.cell{background:#1b263b;text-align:center;padding:8px;min-width:0;border-radius:8px}
figure{margin:0 0 6px;background:var(--bg,#303848);padding:10px 0}
img{max-width:100%;vertical-align:middle}a{display:block}button{cursor:pointer}
</style><header><h1>XE3953 · Varianti grafiche</h1>
<input id="q" placeholder="Filtra per nome" value="CmD24">
<button onclick="showAll()">Tutte</button>
<label><input type="checkbox" id="complete" checked> Solo famiglie complete</label>
<button onclick="document.body.style.setProperty('--bg',this.dataset.light?'#303848':'#ddd');this.dataset.light=this.dataset.light?'':'1'">Cambia fondo</button>
<small id="count"></small><div class="cols"><b>Nm</b><b>Pu</b><b>Sl</b><b>Td</b></div></header>"""]
rows = []
for base, group in sorted(groups.items()):
    page.append(f'<article data-name="{base}" data-n="{len(group)}"><h3>{base.rstrip("_")}</h3><section>')
    for state in states:
        page.append('<div class="cell">')
        for digest, w, h, alpha, light in sorted(group.get(state, [])):
            rows.append([base,state,digest,w,h,round(alpha,2),round(light,2)])
            page.append(f'<figure><a href="{digest}.png"><img alt="{base}{state}" src="{digest}.png"></a></figure><small>{w} × {h} · {digest[:8]}</small>')
        page.append('</div>')
    page.append('</section></article>')
page.append("""<script>
const search=document.querySelector('#q'), check=document.querySelector('#complete');
function filterRows(){
let n=0;
for(const item of document.querySelectorAll('article')){
item.hidden=(check.checked && item.dataset.n!=='4') || !item.dataset.name.toLowerCase().includes(search.value.trim().toLowerCase());
if(!item.hidden)n++;
}
document.querySelector('#count').textContent=n+' famiglie';
}
function showAll(){search.value='';check.checked=false;filterRows()}
search.oninput=check.onchange=filterRows;filterRows()
</script></html>""")
(root/"states.html").write_text("\n".join(page),encoding="utf-8")
with (root/"states.csv").open("w",newline="",encoding="utf-8") as dst:
    writer=csv.writer(dst)
    writer.writerow(["family","suffix","sha256","width","height","mean_alpha","mean_luma_on_black"])
    writer.writerows(rows)
print(len(groups),"families,",sum(len(g)==4 for g in groups.values()),"complete,",len(rows),"variants")
print(root/"states.html")
