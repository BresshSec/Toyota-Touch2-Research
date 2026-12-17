"""Stand-alone ARM Linux user-mode check. No firmware or hardware required."""
from pathlib import Path
import hashlib
import shutil
import subprocess
import sys
import tempfile

SOURCE = """
#include <stdio.h>
int main(void) {
    unsigned char row[800*3];
    for (unsigned y=0; y<480; ++y) {
        for (unsigned x=0; x<800; ++x) {
            row[3*x] = x*255/799;
            row[3*x+1] = y*255/479;
            row[3*x+2] = ((x/80+y/80)%2) ? 210 : 45;
        }
        if (fwrite(row,1,sizeof row,stdout)!=sizeof row) return 1;
    }
    return fflush(stdout)!=0;
}
"""

def reference():
    return bytes(c for y in range(480) for x in range(800)
                 for c in (255*x//799, 255*y//479, (45,210)[(x//80+y//80)%2]))

def verify(data):
    if data != reference():
        raise ValueError("RGB frame mismatch")
    print("800x480 RGB SHA-256:", hashlib.sha256(data).hexdigest())

def main():
    cc = shutil.which("arm-linux-gnueabi-gcc")
    emulator = shutil.which("qemu-arm") or shutil.which("qemu-arm-static")
    if not cc or not emulator:
        sys.exit("Install with sudo apt install qemu-user gcc-arm-linux-gnueabi libc6-dev-armel-cross")
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp)/"frame"
        subprocess.run([cc,"-O2","-static","-x","c","-","-o",str(exe)],
                       input=SOURCE.encode(),check=True,timeout=60)
        header = exe.read_bytes()[:20]
        if header[:6]!=b"\x7fELF\x01\x01" or int.from_bytes(header[18:20],"little")!=40:
            sys.exit("Unexpected ELF type")
        print("ELF32 ARM little-endian OK")
        frame = subprocess.check_output([emulator,str(exe)],timeout=30)
        verify(frame)
    out = Path("preview/arm-test.ppm")
    out.parent.mkdir(exist_ok=True)
    out.write_bytes(b"P6\n800 480\n255\n"+frame)
    print("PASS: ARM user-mode CPU test only.",out)

if __name__=="__main__":
    main()
