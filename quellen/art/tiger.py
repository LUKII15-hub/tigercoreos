import subprocess; from PIL import Image
subprocess.run("rsvg-convert -w 288 -h 272 tiger.svg -o tiger.png",shell=True,check=True); im=Image.open("tiger.png").convert("RGBA").resize((36,34),Image.BOX); out=[]
f=lambda p,k: f"\x1b[{k};2;{p[0]};{p[1]};{p[2]}m"
for y in range(0,34,2):
    l=""
    for x in range(36):
        a,b=im.getpixel((x,y)),im.getpixel((x,y+1)); A,B=a[3]>110,b[3]>110
        l+="\x1b[0m"+(f(a,38)+f(b,48)+"▀" if A and B else f(a,38)+"▀" if A else f(b,38)+"▄" if B else " ")
    out.append(l+"\x1b[0m")
open("tiger.txt","w").write("\n".join(out)+"\n")
