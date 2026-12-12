import glob,random,numpy as np,cv2,sys,subprocess
from PIL import Image,ImageDraw,ImageFont
out=sys.argv[1];N=int(sys.argv[2]);seed=int(sys.argv[3]);random.seed(seed);np.random.seed(seed)
fl=subprocess.run(["fc-list",":","file","style"],capture_output=True,text=True).stdout.splitlines()
files=[]
for l in fl:
    f=l.split(":")[0].strip()
    if not f.endswith((".ttf",".otf")):continue
    if any(k in l.lower() for k in ["cjk","emoji","symbol","math","icon","italic","oblique","comic","script","hand","dingbat","awesome","music","bravura","leland","petaluma","gootville","thin","extralight","hair","slanted","dunhill","caps","ipa","loma","porson"]):continue
    files.append(f)
files=sorted(set(files))
good=[]
for f in files:
    try:
        ft=ImageFont.truetype(f,40)
        a=np.array(ft.getmask("8"));b=np.array(ft.getmask("￿"));c=np.array(ft.getmask("0"))
        if a.size==0 or (a.shape==b.shape and (a==b).all()) or (a.shape==c.shape and (a==c).all()):continue
        good.append(f)
    except Exception:pass
print(len(good),"Schriften",file=sys.stderr)
S=64; C=3*S  # Leinwand 3 Linienabstände
NEG=list("TABxhpsHPX/()~+-.:|")+["T","A","B","T","A","B"]
FC={}
def glyph(ch,f,h):
    key=(f,int(h*1.45)//4*4)
    if key not in FC:FC[key]=ImageFont.truetype(f,max(8,key[1]))
    ft=FC[key];m=ft.getmask(ch,mode="L");a=np.array(m,dtype=np.uint8).reshape(m.size[1],m.size[0])
    ys,xs=np.nonzero(a>40)
    if len(ys)==0:return None
    a=a[ys.min():ys.max()+1,xs.min():xs.max()+1]
    sc=h/a.shape[0]
    if ch in "-~.:+": sc=h*0.6/max(a.shape)
    a=cv2.resize(a,(max(1,int(a.shape[1]*sc*random.uniform(0.7,1.15))),max(1,int(a.shape[0]*sc))),interpolation=cv2.INTER_AREA)
    if random.random()<0.25:a=cv2.dilate(a,np.ones((3,3),np.uint8))
    return a.astype(np.float32)/255
def paste(ink,g,cx,cy,knock):
    h,w=g.shape;x0=int(round(cx-w/2));y0=int(round(cy-h/2))
    if knock>=0:
        m=int(knock*S);ink[max(0,y0-m):y0+h+m,max(0,x0-m):x0+w+m]=0
    xa,ya=max(0,x0),max(0,y0);xb,yb=min(C,x0+w),min(C,y0+h)
    if xb<=xa or yb<=ya:return
    ink[ya:yb,xa:xb]=np.maximum(ink[ya:yb,xa:xb],g[ya-y0:yb-y0,xa-x0:xb-x0])
def sample():
    ink=np.zeros((C,C),np.float32);cy=C/2;cx=C/2
    lt=random.uniform(0.03,0.1)*S;ld=random.uniform(0.45,1.0);ang=random.uniform(-3,3)
    r=random.random()
    if r<0.78:lab=random.randint(0,9)
    else:lab=10
    f=random.choice(good);h=random.uniform(0.55,0.92)*S
    knock=random.uniform(0,0.12) if random.random()<0.45 else -1
    # Linien zuerst
    for k in (-1,0,1):
        y=cy+k*S+random.uniform(-0.05,0.05)*S
        if random.random()<0.08 and k==0:continue
        ink[int(y-lt/2):int(y+lt/2)+1,:]=np.maximum(ink[int(y-lt/2):int(y+lt/2)+1,:],ld)
    if random.random()<0.05:  # Taktstrich
        x=int(cx+random.uniform(-1,1)*S);ink[:,x:x+max(1,int(lt))]=ld
    jx,jy=random.uniform(-0.09,0.09)*S,random.uniform(-0.09,0.09)*S
    if lab<10:
        g=glyph(str(lab),f,h)
        if g is None:return None
        paste(ink,g,cx+jx,cy+jy,knock)
        if random.random()<0.35: # Nachbarziffer (zweistellig)
            g2=glyph(str(random.randint(0,9)),f,h)
            if g2 is not None:
                side=random.choice((-1,1));d=(g.shape[1]+g2.shape[1])/2+random.uniform(0.02,0.15)*S
                paste(ink,g2,cx+jx+side*d,cy+jy,knock)
    else:
        t=random.random()
        if t<0.35:
            ch=random.choice(NEG);g=glyph(ch,f,h)
            if g is None:return None
            paste(ink,g,cx+jx,cy+jy,knock)
        elif t<0.65: # halbe Ziffer (versetzt)
            g=glyph(str(random.randint(0,9)),f,h)
            if g is None:return None
            off=random.choice((-1,1))*random.uniform(0.55,0.9)*g.shape[1]
            paste(ink,g,cx+jx+off,cy+jy+random.uniform(-0.3,0.3)*S*(random.random()<0.3),knock)
        elif t<0.8: # Notenkopf / Fleck
            e=np.zeros((C,C),np.float32);cv2.ellipse(e,(int(cx+jx),int(cy+jy)),(int(random.uniform(0.2,0.45)*S),int(random.uniform(0.15,0.35)*S)),random.uniform(-30,30),0,360,1.0,-1);ink=np.maximum(ink,e)
        elif t<0.9: # nur Linie, evtl. Ende
            if random.random()<0.5: ink[:,:int(cx+random.uniform(-0.4,0.4)*S)]=0
        else: # zwei Ziffern so, dass die Mitte dazwischen liegt
            g=glyph(str(random.randint(0,9)),f,h);g2=glyph(str(random.randint(0,9)),f,h)
            if g is None or g2 is None:return None
            paste(ink,g,cx-g.shape[1]/2-0.04*S,cy+jy,knock);paste(ink,g2,cx+g2.shape[1]/2+0.04*S,cy+jy,knock)
    M=cv2.getRotationMatrix2D((cx,cy),ang,1.0);ink=cv2.warpAffine(ink,M,(C,C))
    b=random.uniform(0,1.1)
    if b>0.3:ink=cv2.GaussianBlur(ink,(0,0),b*S/16)
    ink=ink*random.uniform(0.6,1.0)+np.random.normal(0,random.uniform(0,0.06),ink.shape)
    w=int(1.1*S);x0=int(cx-w/2);crop=ink[x0:x0+w,x0:x0+w]
    p=cv2.resize(crop,(16,16),interpolation=cv2.INTER_AREA)
    return np.clip(p,0,1),lab
X=[];Y=[]
while len(X)<N:
    r=sample()
    if r is None:continue
    X.append((r[0]*255).astype(np.uint8));Y.append(r[1])
np.savez_compressed(out,X=np.array(X),y=np.array(Y))
