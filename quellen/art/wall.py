import numpy as np, sys
from PIL import Image, ImageFilter
from scipy.ndimage import gaussian_filter as G, distance_transform_edt as D
W,H=2560,1440; w,h=1440,880; PX,PY=80,80
def sm(a,b,x): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def field(seed,scale):
    r=np.random.default_rng(seed); n=G(r.standard_normal((h+400,w+400)),scale)[200:-200,200:-200]; return n/n.std()
y,x=np.mgrid[0:h,0:w].astype(float); u=(x-PX)/1280; v=(y-PY)/720
n1=field(11,150); n2=field(5,70); n3=field(8,46)
# flowing stripes, tapering like on a tiger
ph=u*6.6-v*1.5+.95*np.sin(v*3.4+u*1.9)+.34*n1+.13*n2+.35*np.sin(v*7+u*4+n1*.7)
tri=np.abs(((ph)%1)-.5)*2                    # 0 centre of the dark stripe, 1 centre of the bright one
width=.50+.24*np.sin(v*5.2+np.floor(ph+.0)*2.3+n1*.5)*sm(0,.35,np.abs((ph%1)-.0)*1)*sm(0,.35,1-(ph%1))+.02*n3
mask=sm(-.014,.014,tri-width)
big=(tri-width)>0
def height(m,r):                              # soft pillow: round edges, flat top
    d=D(m); t=np.clip(d/r,0,1); return np.sqrt(np.clip(1-(1-t)**2,0,1))*r
z=G(height(big,64),5.5)*1.12+n2*5+n1*9
def light(z,l,p):
    gy,gx=np.gradient(z); nrm=np.dstack([-gx,-gy,np.ones_like(z)]); nrm/=np.linalg.norm(nrm,axis=2,keepdims=True)
    l=np.array(l,float); l/=np.linalg.norm(l); hv=l+np.array([0,0,1.]); hv/=np.linalg.norm(hv)
    return np.clip(nrm@l,0,1),np.clip(nrm@hv,0,1)**p,1-nrm[...,2]
d1,s1,f=light(z,(-.55,-.75,.62),60); d2,s2,_=light(z,(.8,.35,.35),18)
foc=np.exp(-(((u-.72)/.52)**2+((v-.40)/.70)**2)); lum=.16+1.0*foc
def make(name,hi,mid,lo,dark,spec):
    hi,mid,lo,dark,spec=(np.array(c,float) for c in (hi,mid,lo,dark,spec)); t=np.clip(v*.75+.25*(1-u)+.10*n1,0,1)[...,None]
    col=np.where(t<.5,hi*(1-t*2)+mid*(t*2),mid*(2-t*2)+lo*(t*2-1))
    o=col*(.20+.98*d1[...,None])+spec*(s1*1.0)[...,None]+hi*(s2*.18)[...,None]
    b=dark*(.55+.9*d1[...,None])+mid*(f*.05)[...,None]+mid*(s2*.03)[...,None]
    m=mask[...,None]; sh=G(np.roll(mask,(9,7),(0,1)),9)[...,None]; b=b*(1-.55*sh)     # contact shadow
    im=(o*m+b*(1-m))*lum[...,None]; im+=G(mask*foc,46)[...,None]*mid*.10
    im=255*(1-np.exp(-np.clip(im,0,None)/255*1.35))/(1-np.exp(-1.35))
    im=Image.fromarray(np.clip(im,0,255).astype('uint8')[PY:-PY,PX:-PX]).resize((W,H),Image.LANCZOS)
    a=np.asarray(im).astype(float)+np.random.default_rng(1).normal(0,1.1,(H,W,1)); Image.fromarray(np.clip(a,0,255).astype('uint8')).save(name)
P={'1-Tiger':((255,146,34),(255,98,8),(226,34,4),(17,11,9),(255,236,205)),
 '2-Eis':((150,232,255),(38,158,255),(14,62,190),(14,20,30),(236,250,255)),
 '3-Lila':((232,160,255),(158,72,255),(74,20,176),(24,17,34),(250,238,255)),
 '4-Magma':((255,120,60),(240,36,16),(120,4,10),(24,11,11),(255,222,200)),
 '5-Dschungel':((190,244,120),(54,186,84),(6,92,64),(13,24,18),(240,255,226)),
 '6-Gold':((255,232,150),(240,178,52),(150,84,10),(26,21,14),(255,250,228))}
for k,p in P.items():
    if len(sys.argv)<2 or k in sys.argv[1:]: make(k+'.png',*p)
