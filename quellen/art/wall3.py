"""picture of the look ULTIMATE: black waves with golden edges"""
import numpy as np, sys
from PIL import Image
from scipy.ndimage import gaussian_filter as G
W,H=1920,1080; S=2; w,h=W*S,H*S; y,x=np.mgrid[0:h,0:w].astype(np.float32); u=x/w*16/9; v=y/h; rng=np.random.default_rng(27)
def noi(seed,s):
    r=np.random.default_rng(seed); k=s*S/6; n=G(r.standard_normal((int(h/k)+4,int(w/k)+4)).astype(np.float32),3,mode="wrap"); n/=n.std(); return np.asarray(Image.fromarray(n).resize((w,h),Image.BICUBIC))
f=(u*.62+v*.95)*5.2+.95*noi(1,520)+.40*noi(2,260); t=f-np.floor(f); gy,gx=np.gradient(f); g=np.hypot(gx,gy)+1e-5
d=np.minimum(t,1-t)/g/S                                    # distance to the edge in pixels
z=np.sin(t*np.pi)**.55; li=np.clip((-gx*.55-gy*.8)/g*(0.5-t)*2,-1,1)
im=np.zeros((h,w,3),np.float32)+np.array([9,8,8],np.float32); im+=(np.clip(li,0,1)**2.2*z*34)[...,None]*np.array([1,.93,.82]); im+=(np.exp(-((t-.30)/.07)**2)*np.clip(.35+.65*noi(5,420)*.5,0,1)*20)[...,None]
k=np.clip(.45+.55*noi(7,380)*.7+.25,0.12,1.25); core=np.exp(-(d/2.1)**2); halo=np.exp(-d/16)*(t<.5)+np.exp(-d/5)*(t>=.5)
gold=np.array([255,196,84],np.float32); hell=np.array([255,240,196],np.float32); im+=(halo*k*.34)[...,None]*gold; im=im*(1-(core*k.clip(0,1))[...,None])+(core*k.clip(0,1))[...,None]*(gold*(1-(k[...,None]-.6).clip(0,1))+hell*(k[...,None]-.6).clip(0,1))
im=np.asarray(Image.fromarray(np.clip(im,0,255).astype('uint8')).resize((W,H),Image.LANCZOS)).astype(np.float32); Y,X=np.mgrid[0:H,0:W]; im*=(1-.42*(((X/W-.5)**2+(Y/H-.5)**2)/.5))[...,None]; im+=rng.normal(0,.5,(H,W,1))
Image.fromarray(np.clip(im,0,255).astype('uint8')).save(sys.argv[1],optimize=True)
