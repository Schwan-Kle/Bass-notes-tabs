import numpy as np,cv2
def binimg(imgf):
    g=cv2.imread(imgf,0)
    return cv2.adaptiveThreshold(g,255,cv2.ADAPTIVE_THRESH_MEAN_C,cv2.THRESH_BINARY_INV,41,12)>0
def trace(bw,ys0,xc,sp,xmin=0,xmax=None):
    """5 Linien ab Spalte xc nach links und rechts verfolgen. ys0: y der Linien oben->unten bei xc (Bildpixel)."""
    H,W=bw.shape;xmax=W-1 if xmax is None else xmax
    res={int(xc):list(ys0)}
    for d in (-1,1):
        ys=np.array(ys0,float);miss=0;x=int(xc);last=x;tol=max(2,0.18*sp);maxt=max(3,0.3*sp)
        while xmin<x+d<xmax:
            x+=d;found=[]
            for k in range(5):
                best=None
                for y in range(int(ys[k]-tol),int(ys[k]+tol)+1):
                    if 0<=y<H and bw[y,x]:
                        a=y
                        while a>0 and bw[a-1,x]:a-=1
                        b=y
                        while b<H-1 and bw[b+1,x]:b+=1
                        if b-a+1<=maxt:
                            c=(a+b)/2
                            if best is None or abs(c-ys[k])<abs(best-ys[k]):best=c
                found.append(best)
            ok=[k for k in range(5) if found[k] is not None]
            if len(ok)>=2:
                sh=np.median([found[k]-ys[k] for k in ok])
                for k in range(5):ys[k]=found[k]*0.5+(ys[k]+sh)*0.5 if found[k] is not None else ys[k]+sh
                miss=0;last=x;res[x]=list(ys)
            else:
                miss+=1;res[x]=list(ys)
                if miss>8*sp:break
        # nach dem Ende hinaus verfolgte Spalten wieder entfernen
        for xx in list(res):
            if (xx-last)*d>0:del res[xx]
    xs=sorted(res);return xs,np.array([res[x] for x in xs])
