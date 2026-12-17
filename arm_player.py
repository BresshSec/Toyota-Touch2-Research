"""XE3953 offline UI test. QEMU renders RGB; Tk displays it. No vehicle I/O."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from PIL import Image, ImageDraw, ImageFont

C = r"""
#include <stdio.h>
#include <string.h>
#define W 800
#define H 480
#define N (W*H*3)
static unsigned char base[N], frame[N], layer[N];
static int panel=0, repeat=0, mix=0, fade=0;
static void box(int x,int y,int w,int h,int r,int g,int b,int a){
    int rgb[3]={r,g,b};
    for(int j=y;j<y+h;j++) for(int i=x;i<x+w;i++)
        for(int k=0;k<3;k++){
            unsigned char *p=frame+3*(j*W+i)+k;
            *p=(*p*(255-a)+rgb[k]*a)/255;
        }
}
int main(void){
    int x,y,playing,pos,vol,label,action;
    if(fread(base,1,N,stdin)!=N || fread(layer,1,N,stdin)!=N) return 2;
    while(scanf("%d%d%d%d%d%d",&x,&y,&playing,&pos,&vol,&label)==6){
        action=0;
        if(x>=0 && x<W && y>=0 && y<H){
            if(panel){
                if(y>=198 && y<282 && x>=170 && x<630)
                    action=100+(x-170)*100/459;
                else panel=0;
            }else if(y>=395){
                if(x<129) action=1;
                else if(x<212) repeat=!repeat;
                else if(x<295) mix=!mix;
                else if(x<721) action=1;
                else panel=1;
            }else if(x>=270 && x<376 && y>=314 && y<385) action=2;
        }
        memcpy(frame,base,N);
        if(label) for(int j=82;j<254;j++)
            memcpy(frame+3*(j*W+440),layer+3*(j*W+440),350*3);
        if(repeat) box(133,403,83,53,56,180,255,110);
        if(mix) box(216,403,83,53,56,180,255,110);
        if(playing){
            box(303,330,49,41,26,48,76,255);
            box(317,339,6,24,255,255,255,255);
            box(331,339,6,24,255,255,255,255);
        }
        if(pos>0 && pos<=1000) box(386,358,395*pos/1000,5,105,218,255,255);
        fade+=panel?1:-1;
        if(fade<0) fade=0;
        if(fade>4) fade=4;
        if(fade){
            box(0,0,W,H,0,0,0,fade*34);
            int top=143+12*(4-fade);
            box(130,top,540,184,16,30,50,250);
            box(170,top+90,460,12,65,84,108,255);
            if(vol>=0 && vol<=100) box(170,top+90,460*vol/100,12,105,218,255,255);
            for(int i=0;i<5;i++) box(170+i*11,top+64-7*i,7,8+7*i,220,239,255,255);
        }
        printf("%d %d %d %d %d\n",action,repeat,mix,panel,fade);
        if(fwrite(frame,1,N,stdout)!=N || fflush(stdout)) return 3;
    }
    return 0;
}
"""
SIZE = (800,480)
ROOT = Path(__file__).resolve().parent
BASE = ROOT/"preview/layout/bluetooth-1_61.png"


def build(folder):
    cc = shutil.which("arm-linux-gnueabi-gcc")
    qemu = shutil.which("qemu-arm") or shutil.which("qemu-arm-static")
    if not (cc and qemu):
        sys.exit("Install qemu-user gcc-arm-linux-gnueabi libc6-dev-armel-cross")
    target = Path(folder)/"render"
    subprocess.run([cc,"-O2","-static","-Wall","-x","c","-","-o",str(target)],
                   input=C.encode(),check=True,timeout=90)
    header = target.read_bytes()[:20]
    if header[:6]!=b"\x7fELF\x01\x01" or header[18:20]!=b"\x28\x00":
        sys.exit("Expected ARM ELF32 little endian")
    return [qemu,str(target)]


def selftest(cmd, raw):
    events = [(-1,-1),(155,420),(240,420),(500,420),(320,350),(755,420),
              (629,240),(50,50)]
    stream = raw*2+b"".join(f"{x} {y} 0 0 70 0\n".encode() for x,y in events)
    result = subprocess.run(cmd,input=stream,stdout=subprocess.PIPE,timeout=30,check=True)
    import io
    buf = io.BytesIO(result.stdout)
    for i,expected in enumerate([(0,0,0,0),(0,1,0,0),(0,1,1,0),(1,1,1,0),
                                 (2,1,1,0),(0,1,1,1),(200,1,1,1),(0,1,1,0)]):
        values = tuple(map(int,buf.readline().split()))
        frame = buf.read(len(raw))
        if values[:4]!=expected or len(frame)!=len(raw):
            sys.exit(f"FAIL event {i}: {values}")
        if (i==0 and frame!=raw) or (i==1 and frame==raw):
            sys.exit("FAIL frame comparison")
    print("PASS | ARM RGB 800x480 | 8 events | base SHA256", hashlib.sha256(raw).hexdigest())


def window(cmd, base):
    import tkinter as tk
    from tkinter import filedialog
    from PIL import ImageTk
    import random
    win = tk.Tk()
    win.title("XE3953 | ARM · simulatore offline")
    win.resizable(False,False)
    win.configure(bg="#101a2b")
    screen = tk.Label(win,bd=0,highlightthickness=0,cursor="hand2")
    screen.pack()
    status = tk.StringVar(value="Sfoglia per scegliere audio locale · Ingranaggi per il volume · Esc per uscire")
    tk.Label(win,textvariable=status,bg="#101a2b",fg="#bde6ff",width=88,pady=9).pack()
    proc = None
    tracks = []
    idx = 0
    playing = paused = repeat = mix = False
    volume = 70
    sound = channel = None
    elapsed = 0
    from time import monotonic
    started = monotonic()
    try:
        from pygame import mixer
        mixer.init()
    except Exception as exc:
        mixer = None
        status.set("Audio non disponibile: "+str(exc))

    def launch():
        nonlocal proc
        if proc:
            proc.stdin.close()
            proc.wait(timeout=5)
            proc.stdout.close()
        layer = base.copy()
        if tracks:
            draw = ImageDraw.Draw(layer)
            try:
                font = ImageFont.truetype("DejaVuSans.ttf",21)
            except OSError:
                font = ImageFont.load_default()
            parts = Path(tracks[idx]).stem.split(" - ",1)
            for y,text in zip((98,155,212),(parts[-1],f"{idx+1} / {len(tracks)}",parts[0] if len(parts)>1 else "")):
                draw.text((443,y),text[:29],font=font,fill="white")
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        proc.stdin.write(base.tobytes()+layer.tobytes())
        proc.stdin.flush()
        if repeat:
            render(150,420)
        if mix:
            render(230,420)

    def start(i):
        nonlocal idx,sound,channel,playing,paused,started,elapsed
        if not mixer or not tracks:
            return
        idx = i % len(tracks)
        if channel:
            channel.stop()
        playing = paused = False
        elapsed = 0
        try:
            sound = mixer.Sound(tracks[idx])
            channel = mixer.Channel(0)
            channel.set_volume(volume/100)
            channel.play(sound)
            started = monotonic()
            playing = True
            status.set("Audio locale · ← precedente · → successivo · Spazio pausa · Esc esci")
        except Exception as exc:
            sound = None
            status.set("Errore audio: "+str(exc))
        launch()

    def choose():
        nonlocal tracks
        if not mixer:
            status.set("Audio non disponibile. Verifica python3-pygame e l'uscita audio della VM.")
            return
        files = filedialog.askopenfilenames(filetypes=[("Audio locale","*.ogg *.wav *.mp3")])
        if files:
            tracks = files
            start(0)

    def render(x=-1,y=-1):
        nonlocal repeat,mix,playing,paused,elapsed,started,volume
        sec = elapsed+(monotonic()-started if playing else 0)
        pos = min(1000,int(1000*sec/max(.01,sound.get_length()))) if sound else 0
        proc.stdin.write(f"{x} {y} {int(playing)} {pos} {volume} {int(bool(tracks))}\n".encode())
        proc.stdin.flush()
        action,repeat,mix,panel,fade = map(int,proc.stdout.readline().split())
        frame = proc.stdout.read(800*480*3)
        screen.photo = ImageTk.PhotoImage(Image.frombytes("RGB",SIZE,frame))
        screen.configure(image=screen.photo)
        if action==1 or (action==2 and not sound):
            choose()
        elif action==2:
            if playing:
                elapsed = sec
                channel.pause()
            else:
                channel.unpause()
                started = monotonic()
            playing = not playing
            paused = not playing
        elif action>=100:
            volume = action-100
            if channel:
                channel.set_volume(volume/100)
            status.set(f"Volume {volume}% · Clic fuori dalla barra per tornare")
        elif panel:
            status.set(f"Volume {volume}% · Clic fuori dalla barra per tornare")
        elif x>=0:
            status.set(f"Ripeti {'ON' if repeat else 'OFF'} · Casuale {'ON' if mix else 'OFF'} · Esc esci")
        return fade, panel

    def tick():
        if playing and not channel.get_busy():
            start(idx if repeat else (random.randrange(len(tracks)) if mix else idx+1))
        fade,panel = render()
        win.after(45 if fade!=4*panel else 180,tick)

    screen.bind("<Button-1>",lambda e:render(e.x,e.y))
    win.bind("<space>",lambda e:render(320,350))
    win.bind("<Left>",lambda e:start(idx-1))
    win.bind("<Right>",lambda e:start(idx+1))
    win.bind("<Escape>",lambda e:win.destroy())
    try:
        launch()
        tick()
        win.mainloop()
    finally:
        if proc:
            proc.stdin.close()
            proc.wait(timeout=5)
        if mixer:
            mixer.quit()


if __name__=="__main__":
    if not BASE.exists():
        sys.exit("Run python3 bluetooth.py ../13TXDAEU-CA82_9999.kwi first")
    with Image.open(BASE) as image:
        if image.size!=SIZE:
            sys.exit("Expected 800x480 background")
        base=image.convert("RGB")
    with tempfile.TemporaryDirectory() as folder:
        command=build(folder)
        selftest(command,base.tobytes())
        if "--test" not in sys.argv:
            window(command,base)
