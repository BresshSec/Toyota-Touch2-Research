"""Native ARM software renderer for a simulated hybrid dashboard. No vehicle I/O."""
from pathlib import Path
import subprocess, shutil, sys, hashlib

C = r"""
typedef unsigned char u8;
static u8 pixels[480][800][3];
static void box(int x,int y,int w,int h,unsigned c){
 for(int j=y;j<y+h;j++)for(int i=x;i<x+w;i++){
  u8 *p=pixels[j][i];p[0]=c>>16;p[1]=c>>8;p[2]=c;
 }
}
static const unsigned font[][5]={
 {126,9,9,9,126},{127,73,73,73,54},{62,65,65,65,34},{127,65,65,34,28},
 {127,73,73,73,65},{127,9,9,9,1},{62,65,73,73,122},{127,8,8,8,127},
 {0,65,127,65,0},{32,64,65,63,1},{127,8,20,34,65},{127,64,64,64,64},
 {127,2,12,2,127},{127,4,8,16,127},{62,65,65,65,62},{127,9,9,9,6},
 {62,65,81,33,94},{127,9,25,41,70},{38,73,73,73,50},{1,1,127,1,1},
 {63,64,64,64,63},{31,32,64,32,31},{127,32,24,32,127},{99,20,8,20,99},
 {3,4,120,4,3},{97,81,73,69,67}
};
static void label(int x,int y,int s,const char *t,unsigned c){
 for(;*t;t++,x+=6*s)if(*t>='A'&&*t<='Z')
  for(int i=0;i<5;i++)for(int j=0;j<7;j++)
   if(font[*t-'A'][i]&(1<<j))box(x+i*s,y+j*s,s,s,c);
}
static void flow(int x,int y,int len,int vertical,int t,unsigned col){
 box(x,y,vertical?6:len,vertical?len:6,0x354560);
 if(col)for(int i=0;i<len;i++)if(((i-t)&31)<16)
  box(x+(vertical?0:i),y+(vertical?i:0),vertical?6:1,vertical?1:6,col);
}
void *render(unsigned mode,unsigned t){
 mode&=3;t&=31;
 const unsigned white=0xeff5ff,gray=0x9aaec9,amber=0xffb354;
 unsigned hue=mode==2?0x55efba:mode==3?gray:0x68ddff;
 int phase=mode==2?(int)t:-(int)t;
 const char *names[]={"ELETTRICO","COMBINATO","RECUPERO","FERMO"};
 box(0,0,800,480,0x0c1226);
 box(24,78,752,292,0x15213a);
 label(32,26,3,"YARIS",white);label(142,26,3,"HYBRID",hue);
 label(616,29,2,"ARM   DEMO",gray);
 for(int x=112;x<=672;x+=560){
  box(x-5,141,10,166,0x61728b);
  for(int y=107;y<=301;y+=194){
   box(x-43,y,86,40,0x080f20);
   for(int a=-34;a<=34;a+=10)box(x+a,y+5,4,30,0x36435b);
  }
 }
 unsigned power=mode==3?0:hue;
 flow(109,147,90,1,phase,power);
 flow(109,243,58,1,-phase,power);
 flow(109,237,482,0,phase,power);
 flow(109,177,154,0,phase,mode==1?amber:0);
 box(227,116,112,68,0x465775);
 for(int i=0;i<4;i++)box(236+i*25,126,18,44,mode==1&&((t/8+i)&1)?amber:0x23304c);
 label(356,139,2,"TERMICO",mode==1?amber:gray);
 for(int y=-45;y<=45;y++)for(int x=-45;x<=45;x++){
  int r=x*x+y*y;
  if(r<=2025)box(282+x,240+y,1,1,r>1450?hue:0x0c1226);
 }
 label(266,230,3,"EV",hue);label(231,302,2,"ELETTRICO",gray);
 box(529,200,112,80,gray);box(533,204,104,72,0x101c31);
 for(int j=0;j<8;j++)box(539+j*12,211,8,58,j<5?0x57e6b2:0x304364);
 label(539,302,2,"BATTERIA",gray);
 for(int i=0;i<4;i++){
  box(24+i*190,392,182,62,i==mode?hue:0x1b2743);
  label(52+i*190,416,2,names[i],i==mode?0x111932:white);
 }
 return pixels;
}
#ifndef CORE_ONLY
#include <stdio.h>
int main(void){
 int m,t;
 while((m=getchar())!=EOF && (t=getchar())!=EOF){
  if(fwrite(render(m,t),1,sizeof pixels,stdout)!=sizeof pixels||fflush(stdout))return 1;
 }
 return 0;
}
#endif
"""

SIZE = 800*480*3
def test(frame):
    for mode in range(4):
        a,b = frame(mode,0),frame(mode,8)
        assert len(a)==len(b)==SIZE and (a==b)==(mode==3)
        assert a==frame(mode,0)
        print(mode,hashlib.sha256(a).hexdigest())
        Path(f"preview/hybrid-{mode}.ppm").write_bytes(b"P6\n800 480\n255\n"+a)
    print("PASS - 4 demo modes, 800x480 RGB")

def window(frame):
    import pygame as pg
    pg.display.init()
    screen=pg.display.set_mode((800,480))
    pg.display.set_caption("Yaris ARM demo | 1-4 modes | Space auto | Esc")
    clock=pg.time.Clock()
    mode=0
    auto=True
    last=pg.time.get_ticks()
    while True:
        now=pg.time.get_ticks()
        for e in pg.event.get():
            if e.type==pg.QUIT or (e.type==pg.KEYDOWN and e.key==pg.K_ESCAPE):
                pg.quit()
                return
            if e.type==pg.KEYDOWN and e.key==pg.K_SPACE:
                auto=not auto
                last=now
            if e.type==pg.KEYDOWN and pg.K_1<=e.key<=pg.K_4:
                mode=e.key-pg.K_1
                auto=False
            if e.type==pg.MOUSEBUTTONDOWN and e.button==1:
                x,y=e.pos
                if 392<=y<454 and 24<=x<784 and (x-24)%190<182:
                    mode=(x-24)//190
                    auto=False
        if auto and now-last>=5000:
            mode=(mode+1)%4
            last=now
        data=frame(mode,(now//12)%32)
        screen.blit(pg.image.frombuffer(data,(800,480),"RGB"),(0,0))
        pg.display.flip()
        clock.tick(25)

def main():
    cc=shutil.which("arm-linux-gnueabi-gcc")
    emulator=shutil.which("qemu-arm") or shutil.which("qemu-arm-static")
    if not cc or not emulator:
        sys.exit("Install gcc-arm-linux-gnueabi libc6-dev-armel-cross qemu-user python3-pygame")
    Path("preview").mkdir(exist_ok=True)
    exe=Path("preview/hybrid-arm")
    subprocess.run([cc,"-static","-O2","-x","c","-","-o",str(exe)],input=C.encode(),check=True)
    h=exe.read_bytes()[:20]
    if h[:6]!=b"\x7fELF\x01\x01" or h[18:20]!=b"\x28\x00":
        sys.exit("Unexpected ELF type")
    with subprocess.Popen([emulator,str(exe)],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
        def frame(mode,t):
            proc.stdin.write(bytes([mode,t]))
            proc.stdin.flush()
            data=proc.stdout.read(SIZE)
            if len(data)!=SIZE:
                raise RuntimeError("Incomplete ARM frame")
            return data
        test(frame)
        if "--play" in sys.argv:
            window(frame)

if __name__=="__main__":
    main()
