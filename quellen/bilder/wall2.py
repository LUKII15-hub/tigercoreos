"""five more wallpapers, drawn by formulas"""
import numpy as np, sys
from PIL import Image
from scipy.ndimage import gaussian_filter as G, gaussian_filter1d as G1
W,H=1920,1080; S=2; w,h=W,H; y,x=np.mgrid[0:h,0:w].astype(np.float32); u=x/w; v=y/h; out=sys.argv[1]
def sm(a,b,t): t=np.clip((t-a)/(b-a),0,1); return t*t*(3-2*t)
def C(*c): return np.array(c,np.float32)
def grad(stops,t):
    r=np.zeros(t.shape+(3,),np.float32); ps=[p for p,_ in stops]
    for k in range(3): r[...,k]=np.interp(t,ps,[c[k] for _,c in stops])
    return r
def noise(seed,s,a=1,shape=(h,w)):
    r=np.random.default_rng(seed); q=np.zeros(shape,np.float32); amp=1
    for o in range(5):
        k=max(1.2,s/2**o); n=G(r.standard_normal((int(shape[0]/max(1,k/4))+2,int(shape[1]*a/max(1,k/4))+2)).astype(np.float32),4,mode="wrap"); n/=n.std(); n=np.asarray(Image.fromarray(n).resize((shape[1],shape[0]),Image.BICUBIC)); q+=n*amp; amp*=.5
    return q/q.std()
def ridge(seed,base,amp,rough=1):
    r=np.random.default_rng(seed); l=np.zeros(w)
    for o in range(1,9): f=1.3*2**o; p=r.uniform(0,6.28); l+=np.abs(np.sin(np.linspace(0,f*1.57,w)+p+r.uniform(0,2)*np.sin(np.linspace(0,f*.6,w))))*(-.5)**0/ (1.9/rough if o>3 else 1.75)**o*(1 if o%2 else -1)
    l=(l-l.mean())/np.abs(l).max(); return (base-amp*l)*h
def over(im,col,m): m=m[...,None]; return im*(1-m)+col*m
def stars(im,seed,n,mask,big=40):
    r=np.random.default_rng(seed); a=np.zeros((h,w),np.float32); a[r.integers(0,h,n),r.integers(0,w,n)]=r.random(n)**3*1.1; b=np.zeros((h,w),np.float32); b[r.integers(0,h,big),r.integers(0,w,big)]=r.random(big)*26; return im+((a+G(a,.7)*2+G(b,1.5))*mask)[...,None]*C(235,240,255)
def save(im,n,con=1.0):
    r=np.random.default_rng(3); im=im+r.normal(0,.55,(h,w,1)); Image.fromarray(np.clip(im,0,255).astype('uint8')).save(f"{out}/{n}.png",optimize=True)
def below(l,soft=1.2): return np.clip((y-l[None,:])/soft+.5,0,1)
# ---- northern lights over a lake
def nord():
    im=grad([(0,(4,10,30)),(.45,(10,34,66)),(.68,(26,74,96))],v); im=stars(im,4,2600,1-sm(.35,.62,v))
    for sd,c1,c2,b,a in ((1,(60,255,170),(90,120,255),.44,.11),(2,(40,240,200),(190,80,255),.34,.10),(5,(150,255,140),(60,200,255),.52,.07)):
        c=G1(np.random.default_rng(sd).standard_normal(w*2),150)[w//2:w//2+w]; c/=np.abs(c).max(); c=b+a*c+.05*np.sin(u[0]*9+sd); ray=G1(np.random.default_rng(sd+9).standard_normal(w),5); ray=.72+.28*ray/np.abs(ray).max()+.25*(G1(np.random.default_rng(sd+19).standard_normal(w),60)/.05).clip(-1,1); d=c[None,:]-v; g=np.where(d>0,np.exp(-d/(.17*ray.clip(.3,2)[None,:]+.02)),np.exp(d/.012)); g=G(g.astype(np.float32),2.2)*ray[None,:]; t=np.clip(d/.30,0,1)[...,None]; im=im+(C(*c1)*(1-t)+C(*c2)*t)*g[...,None]*.62
    L=.70*h; 
    for sd,b,a,c in ((21,.60,.10,(20,48,70)),(22,.655,.075,(12,32,50)),(23,.69,.04,(6,18,30))): im=over(im,C(*c),below(ridge(sd,b,a)))
    k=int(L); ref=im[:k][::-1][:h-k]; ref=np.concatenate([ref,np.repeat(ref[-1:],max(0,h-k-len(ref)),0)]); wob=(np.sin(np.arange(h-k)*.55)+np.sin(np.arange(h-k)*.21))*np.linspace(.5,7,h-k); ref=np.stack([np.roll(r,int(o),0) for r,o in zip(ref,wob)]); ref=G(ref,(2.2,1.5,0)); im[k:]=ref*np.linspace(.72,.40,h-k)[:,None,None]+C(3,10,18)*.5; im=im+(np.exp(-((y-L)/5)**2)*.10)[...,None]*C(120,255,220); save(im,"7-Nordlicht")
# ---- sunset with misty mountains
def abend():
    im=grad([(0,(44,24,78)),(.22,(120,42,104)),(.42,(232,84,82)),(.56,(255,158,78)),(.68,(255,214,140))],v); sx,sy=.64,.50; d=np.hypot((u-sx)*16/9,v-sy); im=im+(np.exp(-(d/.34)**2)*.34)[...,None]*C(255,170,90); im=over(im,C(255,246,214),1-sm(.070,.0745,d)); n=noise(3,160,1); n=np.asarray(Image.fromarray(n).resize((w,h*4),Image.BICUBIC))[::4][:h]; cl=sm(.5,1.9,noise(8,90)*.5+np.sin(v*50+noise(9,200))*.55+.35)*sm(.05,.2,v)*(1-sm(.44,.56,v)); im=over(im,C(255,150,120),cl*.33)
    for i,(sd,b,a,c,m) in enumerate(((31,.60,.075,(214,104,104),(255,186,140)),(32,.67,.085,(160,66,98),(240,140,120)),(33,.755,.09,(98,40,82),(190,88,104)),(34,.85,.08,(50,22,58),(110,46,80)),(35,.95,.06,(20,10,28),(34,15,40)))): l=ridge(sd,b,a); t=np.clip((y-l[None,:])/(h*.16),0,1)[...,None]; im=over(im,C(*c)*(1-t)+C(*m)*t,below(l))
    save(im,"8-Abendrot")
# ---- space
def weltall():
    im=np.zeros((h,w,3),np.float32)+C(6,6,18); a,b,c=noise(41,420),noise(42,300),noise(43,240); band=np.exp(-((v-.62+.42*(u-.5)+.05*a)/.30)**2); f=band*sm(-.9,2.0,a+.5*b); g=band*sm(-.3,2.3,b+.5*c); im+=f[...,None]*C(70,40,190)*1.1+g[...,None]*C(230,60,130)*.85+(band*sm(.6,2.6,a+c*.7))[...,None]*C(255,170,90)*.9; im*=(1-.62*band*sm(.2,1.7,noise(44,170)+.3*c))[...,None]; im=stars(im,6,5200,.55+.7*band,90)
    px,py,R=1400,420,235; dx,dy=(x-px)/R,(y-py)/R; r=np.hypot(dx,dy); z=np.sqrt(np.clip(1-r*r,0,1)); q=dy*.95+dx*.30; s=np.sin(q*17+noise(45,120)*.55)*.5+np.sin(q*41+.5)*.18; col=grad([(0,(150,60,40)),(.5,(246,150,80)),(1,(255,226,170))],np.clip(.5+s*.55,0,1)); li=np.clip(-dx*.62-dy*.50+z*.62,0,1); m=1-sm(.994,1.004,r)
    im+=(np.exp(-np.clip(r-1,0,9)/.09)*(1-m)*np.clip(.55-dx*.5-dy*.4,0,1))[...,None]*C(255,150,90)*.6
    rx,ry=dx*.955+dy*.296,-dx*.296+dy*.955; rr=np.hypot(rx,ry/.24); ring=sm(1.36,1.42,rr)*(1-sm(2.18,2.24,rr))*(.45+.35*np.sin(rr*46)+.20*np.sin(rr*117))*(1-.85*np.exp(-((rr-1.82)/.03)**2)); ring=np.clip(ring,0,1); rc=C(255,214,168); im=over(im,rc*.82,ring*.72*(ry<0)); im=over(im,col*(li[...,None]*1.12+.02),m); sh=1-.75*((rx>.15)&(np.abs(ry)<.9)&(r>1)&(rx<2.2)&(ry*3.4<rx*.5))*0; im=over(im,rc*.95,ring*.78*(ry>=0)); save(im,"9-Weltall")
# ---- neon
def neon():
    hz=.60; im=grad([(0,(12,6,34)),(.35,(56,14,92)),(.58,(214,42,138)),(.60,(255,120,120))],v); im=stars(im,8,1500,1-sm(.25,.5,v)); d=np.hypot((u-.5)*16/9,v-.43); sun=1-sm(.205,.208,d); t=np.clip((v-.22)/.42,0,1); sc=grad([(0,(255,236,120)),(.5,(255,120,90)),(1,(255,40,150))],t); cut=np.ones_like(v)
    for i in range(7): c0=.43+i*.029; cut*=1-((v>c0)&(v<c0+.004+.0021*i))
    im=im+(np.exp(-(np.clip(d-.2,0,9)/.13))*(1-sun)*.42)[...,None]*C(255,70,150); im=over(im,sc,sun*cut); im=over(im,C(40,10,70),below(ridge(51,.565,.05,1.2))*(np.abs(u-.5)>.0)*sm(.10,.34,np.abs(u-.5))*(v<hz)); lo=v>=hz; p=np.clip((v-hz)/(1-hz),1e-4,1); zz=1/p; gx=(u-.5)*16/9*zz*3.2; aa=zz*.0042; fx=np.abs((gx+.5)%1-.5); fz=np.abs((zz*2.4)%1-.5); lx=np.exp(-(fx/(aa*1.25+.004))**2)+.32*np.exp(-fx/(.05+aa*3)); dz=zz*zz*.0028; lz=np.exp(-((.5-fz)/(dz+.010))**2)+.28*np.exp(-(.5-fz)/(.07+dz)); gl=np.clip(np.maximum(lx,lz),0,1)*np.clip(p*5+.12,0,1); fl=grad([(0,(120,20,110)),(.35,(30,8,58)),(1,(10,4,26))],p); fl=fl+gl[...,None]*(C(255,70,210)*(1-p[...,None])+C(70,210,255)*p[...,None])*.92; im=np.where(lo[...,None],fl,im); im=im+(np.exp(-np.abs(v-hz)/.008)*.55)[...,None]*C(255,170,220); save(im,"10-Neon")
# ---- silk
def seide():
    im=grad([(0,(20,10,8)),(1,(40,14,8))],v)
    for i in range(9):
        r=np.random.default_rng(60+i); a=.16+.095*i; l=(a+.10*np.sin(u*r.uniform(3,5)+r.uniform(0,6))+.05*np.sin(u*r.uniform(6,9)+r.uniform(0,6)))*h; dd=(y-l)/(h*.26); m=sm(-.004,.004,dd); t=np.clip(dd,0,1); k=i/8; c=C(255,186,96)*(1-k)+C(226,40,22)*k; sh=(1-t)**1.7*(.45+.55*np.sin(u*3.1+i*.8)**2)+.05; im=over(im*(1-.50*np.exp(-np.clip(-dd,0,9)/.07)[...,None]*(1-m[...,None])),c*sh[...,None]+C(255,240,220)*(np.exp(-(dd/.010)**2)*.55)[...,None]+C(20,8,8)*(1-sh[...,None]),m)
    save(im,"11-Seide")
for f in (nord,abend,weltall,neon,seide): f()
