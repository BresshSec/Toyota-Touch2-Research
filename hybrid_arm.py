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
static void blend(int x,int y,unsigned c,int a){
 if((unsigned)x>=800||(unsigned)y>=480)return;
 u8 *p=pixels[y][x];
 for(int i=2;i>=0;i--,c>>=8)p[i]=(p[i]*(256-a)+(c&255)*a)>>8;
}
static const u8 masks[]={/*MASKS*/};
static void glyph(int x,int y,int s,int index,unsigned c){
 const int widths[]={0,8,12,18,45},heights[]={0,10,16,24,59};
 const int offsets[]={0,0,80,272,704};
 int w=widths[s],h=heights[s];
 const u8 *mask=masks+37*offsets[s]+index*w*h;
 for(int j=0;j<h;j++)for(int i=0;i<w;i++){
  int a=*mask++;
  if(a)blend(x+i,y+j,c,a);
 }
}
static void label(int x,int y,int s,const char *t,unsigned c){
 for(;*t;t++,x+=s==1?8:6*s){
  if(*t>='A'&&*t<='Z')glyph(x,y,s,*t-'A',c);
  if(*t=='/')glyph(x,y,s,36,c);
 }
}
static void halo(int x,int y,unsigned c){
 for(int i=-42;i<=42;i++)for(int j=-20;j<=20;j++){
  int f=1800-i*i-4*j*j;
  if(f>0)blend(x+i,y+j,c,(f*f)>>14);
 }
}
static void flow(int x,int y,int len,int vertical,int t,unsigned col){
 box(x,y,vertical?6:len,vertical?len:6,0x354560);
 if(col)for(int i=0;i<len;i++)if(((i-t)&31)<16)
  box(x+(vertical?0:i),y+(vertical?i:0),vertical?6:1,vertical?1:6,col);
}
static unsigned mix(unsigned a,unsigned b,int f){
 unsigned c=0;
 for(int i=0;i<24;i+=8)c|=((((a>>i)&255)*(256-f)+((b>>i)&255)*f)>>8)<<i;
 return c;
}
static void card(int x,int y,int w,int h,unsigned a,unsigned b){
 for(int i=0;i<h;i++){
  int r=i<h/2?i:h-i-1;
  int radius=h>=40?16:6, dy=r<radius?radius-r:0, d=0;
  unsigned col=mix(a,b,i*256/h);
  while(d<radius){
   int q=radius*radius-(radius-d)*(radius-d)-dy*dy;
   if(q>=radius)break;
   int alpha=128+q*(radius==16?8:20);
   if(alpha>0){blend(x+d,y+i,col,alpha);blend(x+w-1-d,y+i,col,alpha);}
   d++;
  }
  box(x+d,y+i,w-2*d,1,col);
 }
}
static void home(int mode,int t,int light,int hour,int minute){
 const unsigned white=0xf5f4ff,cyan=0x65eaff,muted=0xbcbdeb;
 const char *names[]={"ELETTRICO","COMBINATO","RECUPERO","FERMO"};
 box(0,0,800,480,0x0d1029);
 label(24,18,2,"YARIS",white);label(100,18,2,"HYBRID",cyan);
 label(631,18,2,"ARM    DEMO",muted);
 card(16,52,342,412,0x242160,0x4d218d);
 for(int y=0;y<241;y++){
  int a=13+y*3/5;
  box(187-a,209+y,2*a,1,mix(0xdbcaff,0x221952,y<120?y*2:240));
  for(int s=-1;s<=1;s+=2){
   box(186+s*a,209+y,3,1,0xefe1ff);
   int pos=183+s*(17+y*4/5);
   if(pos>19&&pos<347)box(pos,209+y,6,1,s<0?cyan:0xf086ff);
   if(((y+64-t*2)&63)<24)box(185+s*(9+y/2),209+y,4,1,white);
  }
 }
 for(int i=0;i<34;i++)box(83+6*i,87+(i-17)*(i-17)/7,3,6,i<21?cyan:0x625997);
 glyph(141,110,4,mode==3?26:30,white);glyph(188,110,4,mode==3?26:34,white);
 label(171,180,1,"KM/H",white);
 halo(187,211,0xe6ccff);
 // Rear silhouette, layered glass, spoiler and bumper
 for(int j=-12;j<=12;j++)for(int i=-82;i<=82;i++){
  int a=190-i*i/36-j*j;
  if(a>0)blend(187+i,399+j,0x070621,a);
 }
 for(int i=-1;i<=1;i+=2){
  card(177+i*49,360,20,42,0x24212e,0x0c0a13);
  card(178+i*63,323,18,10,0xaaa6bf,0x39374c);
 }
 for(int y=0;y<106;y++){
  int w=y<5?36+y*2:y<48?46+(y-5)*15/43:y<92?62:62-(y-92)/2;
  unsigned col=y<51?mix(0xd0d1db,0x626476,y*5):
      y<81?mix(0x9394a2,0x404050,(y-51)*8):mix(0x636270,0x191927,(y-81)*10);
  box(187-w,285+y,2*w,1,col);
  for(int j=0;j<7;j++){
   blend(187-w+j,285+y,0x111020,120-j*16);
   blend(186+w-j,285+y,0x111020,120-j*16);
  }
  if(y>=11&&y<=51){
   int g=39+(y-11)/4;
   box(187-g,285+y,2*g,1,mix(0x5c6784,0x101324,(y-11)*6));
  }
 }
 card(142,289,90,8,0xb7bacb,0x666676);
 box(174,294,26,2,light?0xff3049:0x651525);
 box(163,330,31,2,0x101021);
 card(182,338,10,6,0xcacdd9,0x445179);
 box(151,345,72,2,0xddddee);
 card(165,351,44,13,0xcdcede,0x848692);
 box(132,383,110,4,0x252630);
 for(int i=-1;i<=1;i+=2){
  for(int j=0;j<17;j++){
   int x=39+j/2;
   box(i<0?125:187+x,339+j,62-x,1,mix(light?0xff6273:0x973242,0x780e34,j*13));
  }
  if(light){
   halo(187+51*i,346,0xff2350);
   box(178+i*51,343,18,3,0xffeee0);
  }
 }
 card(376,52,408,123,0x392469,0x191938);
 for(int i=0;i<4;i++)glyph(397+i*45+(i>=2?16:0),84,4,26+(i<2?hour:minute)/(i%2?1:10)%10,white);
 box(488,99,5,5,cyan);box(488,124,5,5,cyan);
 label(638,91,2,"ORA",cyan);label(638,118,2,"LOCALE",muted);
 card(376,188,408,161,0x2d2965,0x191837);
 label(400,212,2,"ENERGIA",muted);label(400,249,3,names[mode],white);
 flow(401,299,260,0,mode==2?t:-t,mode==3?0:mode==2?0x55efba:cyan);
 box(662,281,86,42,muted);box(665,284,80,36,0x131734);
 for(int j=0;j<5;j++)box(669+j*10,288,7,28,0x55efba);
 for(int j=0;j<3;j++)card(376+j*138,363,132,101,j==0?0x337999:j==1?0x6746b6:0x414170,0x242449);
 label(408,405,2,"IBRIDO",white);label(546,405,2,"MODO",white);
 label(676,405,2,"LUCI",light?cyan:white);
}
void *render(unsigned mode,unsigned t){
 if(mode&4){
  home(mode&3,(mode&3)==3?0:t&31,mode&8,((mode>>8)&255)%24,((mode>>16)&255)%60);
  return pixels;
 }
 mode&=3;t&=31;
 const unsigned white=0xeff5ff,gray=0x9aaec9,amber=0xffb354;
 unsigned hue=mode==2?0x55efba:mode==3?gray:0x68ddff;
 int phase=mode==2?(int)t:-(int)t;
 const char *names[]={"ELETTRICO","COMBINATO","RECUPERO","FERMO"};
 box(0,0,800,480,0x0c1226);
 box(24,78,752,292,0x15213a);
 label(32,26,3,"YARIS",white);label(142,26,3,"HYBRID",hue);
 box(630,10,140,54,0x293853);label(676,29,2,"HOME",white);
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
 int m,t,h,n;
 while((m=getchar())!=EOF && (t=getchar())!=EOF && (h=getchar())!=EOF && (n=getchar())!=EOF){
  if(fwrite(render(m|(h<<8)|(n<<16),t),1,sizeof pixels,stdout)!=sizeof pixels||fflush(stdout))return 1;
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
    a=frame(4,0)
    assert a!=frame(4,8) and a!=frame(12,0) and frame(7,0)==frame(7,8)
    assert hit(True,410,405)=="hybrid" and hit(False,680,33)=="home"
    assert hit(True,550,402)=="next" and hit(True,700,400)=="lights"
    assert hit(False,420,402)==2 and hit(True,370,400) is None
    Path("preview/home.ppm").write_bytes(b"P6\\n800 480\\n255\\n"+a)
    print("PASS - Home, touch zones, lights and 4 hybrid modes")

def hit(home,x,y):
    if home:
        if 376<=x<784 and 363<=y<464 and (x-376)%138<132:
            return ("hybrid","next","lights")[(x-376)//138]
        if 376<=x<784 and 188<=y<349:
            return "hybrid"
    elif 630<=x<770 and 10<=y<64:
        return "home"
    elif 392<=y<454 and 24<=x<784 and (x-24)%190<182:
        return (x-24)//190

def window(frame):
    import pygame as pg
    pg.display.init()
    screen=pg.display.set_mode((800,480))
    pg.display.set_caption("Yaris ARM demo | H home | 1-4 modes | Space auto | Esc")
    clock=pg.time.Clock()
    mode=0
    home=True
    lights=True
    auto=True
    last=pg.time.get_ticks()
    old_home=home
    overlay=None
    while True:
        now=pg.time.get_ticks()
        for e in pg.event.get():
            if e.type==pg.QUIT or (e.type==pg.KEYDOWN and e.key==pg.K_ESCAPE):
                pg.quit()
                return
            if e.type==pg.KEYDOWN and e.key==pg.K_SPACE:
                auto=not auto
                last=now
            if e.type==pg.KEYDOWN and e.key==pg.K_h:
                home=True
            if e.type==pg.KEYDOWN and pg.K_1<=e.key<=pg.K_4:
                mode=e.key-pg.K_1
                auto=False
            if e.type==pg.FINGERDOWN:
                action=hit(home,int(e.x*800),int(e.y*480))
            elif e.type==pg.MOUSEBUTTONDOWN and e.button==1 and not getattr(e,"touch",False):
                action=hit(home,*e.pos)
            else:
                continue
            if action=="home": home=True
            elif action=="hybrid": home=False
            elif action=="lights": lights=not lights
            elif action=="next":
                mode=(mode+1)%4
                auto=False
            elif isinstance(action,int):
                mode=action
                auto=False
        if auto and now-last>=5000:
            mode=(mode+1)%4
            last=now
        if home!=old_home:
            overlay=screen.copy()
            switched=now
            old_home=home
        data=frame(mode+(4+8*lights if home else 0),(now//18)%32)
        screen.blit(pg.image.frombuffer(data,(800,480),"RGB"),(0,0))
        if overlay is not None:
            elapsed=now-switched
            if elapsed<220:
                overlay.set_alpha(255-elapsed*255//220)
                screen.blit(overlay,(0,0))
            else:
                overlay=None
        pg.display.flip()
        clock.tick(25)

def source():
    """Rasterize local typefaces once at build time. ARM composites the alpha masks."""
    from PIL import Image, ImageFont, ImageDraw
    paths = [Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
             Path("C:/Windows/Fonts/arial.ttf")]
    path = next((p for p in paths if p.is_file()), None)
    if not path:
        sys.exit("Install fonts-dejavu-core")
    masks = []
    for size, w, h in [(12,8,10),(17,12,16),(28,18,24),(72,45,59)]:
        font = ImageFont.truetype(str(path),size)
        for char in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789/":
            im = Image.new("L",(size*2,size*2))
            ImageDraw.Draw(im).text((size,size),char,font=font,anchor="mm",fill=255)
            im = im.crop(im.getbbox())
            im = im.resize((min(w-1,im.width), min(h,im.height)),Image.Resampling.LANCZOS)
            cell = Image.new("L",(w,h))
            cell.paste(im,((w-im.width)//2,(h-im.height)//2))
            masks.append(cell.tobytes())
    return C.replace("/*MASKS*/", ",".join(map(str,b"".join(masks))))

def main():
    cc=shutil.which("arm-linux-gnueabi-gcc")
    emulator=shutil.which("qemu-arm") or shutil.which("qemu-arm-static")
    if not cc or not emulator:
        sys.exit("Install gcc-arm-linux-gnueabi libc6-dev-armel-cross qemu-user python3-pygame")
    Path("preview").mkdir(exist_ok=True)
    exe=Path("preview/hybrid-arm")
    subprocess.run([cc,"-static","-O2","-x","c","-","-o",str(exe)],input=source().encode(),check=True)
    h=exe.read_bytes()[:20]
    if h[:6]!=b"\x7fELF\x01\x01" or h[18:20]!=b"\x28\x00":
        sys.exit("Unexpected ELF type")
    with subprocess.Popen([emulator,str(exe)],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
        import time
        testing=True
        def frame(mode,t):
            tm=time.gmtime(0) if testing else time.localtime()
            proc.stdin.write(bytes([mode,t,tm.tm_hour,tm.tm_min]))
            proc.stdin.flush()
            data=proc.stdout.read(SIZE)
            if len(data)!=SIZE:
                raise RuntimeError("Incomplete ARM frame")
            return data
        test(frame)
        testing=False
        if "--play" in sys.argv:
            window(frame)

if __name__=="__main__":
    main()
