import json,sys,cv2,numpy as np
sys.path.insert(0,'/home/claude/bass-notes-tabs/omr')
from evaluate import tcG,tcY
ref=json.load(open('ref.json'))
KEYP={'F':3}  # G-Dur: F#
STEP={'C':0,'D':1,'E':2,'F':3,'G':4,'A':5,'B':6}
def nw(D,R):
    n,m=len(D),len(R);S=np.zeros((n+1,m+1));B=np.zeros((n+1,m+1),int)
    S[:,0]=-np.arange(n+1);S[0,:]=-np.arange(m+1);B[1:,0]=2;B[0,1:]=3
    for i in range(1,n+1):
        for j in range(1,m+1):
            c=[S[i-1,j-1]+(2 if D[i-1]==R[j-1] else -1),S[i-1,j]-1,S[i,j-1]-1]
            k=int(np.argmax(c));S[i,j]=c[k];B[i,j]=k+1
    i,j=n,m;al=[]
    while i>0 or j>0:
        k=B[i,j]
        if k==1:al.append((i-1,j-1));i-=1;j-=1
        elif k==2:al.append((i-1,None));i-=1
        else:al.append((None,j-1));j-=1
    return al[::-1]
def accs(seg):
    # gedrucktes Vorzeichen je Note: Takt = 16 Noten, Tonart G-Dur
    out=[]
    for b in range(0,len(seg),16):
        state={}
        for r in seg[b:b+16]:
            from music21 import pitch
            pt=pitch.Pitch(r['name']);key=(pt.step,pt.octave);alt=int(pt.alter)
            cur=state.get(key,1 if pt.step=='F' else 0)
            a=None
            if alt!=cur:a={1:'s',-1:'f',0:'n'}[alt]
            state[key]=alt;out.append(a)
    return out
def build(detf,s0,nst=5,per=32):
    d=json.load(open(detf));img=detf.replace('.det.json','.jpg')
    w0=cv2.imread(img,0).shape[1];s=d['W']/w0
    seg=ref[s0:s0+nst*per];AC=accs(seg)
    G={'staves':[],'notes':[],'rests':[],'bars':[],'accs':[],'keys':[],'tsigs':[],'key':1,'font':'foto','sp':0}
    sps=[]
    for si,st in enumerate(d['staves']):
        top,bot,sp=tcG(st,(st['x0']+st['x1'])/2);sps.append(sp)
        cols=[[[float(x/s),float(tcY(st,x,p)/s)] for p in (8,6,4,2,0)] for x in np.linspace(st['x0'],st['x1'],9)]
        G['staves'].append({'x0':st['x0']/s,'x1':st['x1']/s,'ys':[c[1] for c in cols[0]],'pts':cols})
        h=sorted([i for i in d['items'] if i['st']==si and not i.get('bar') and not i.get('rest')],key=lambda i:i['x'])
        R=seg[si*per:(si+1)*per];al=nw([i['p'] for i in h],[r['p'] for r in R])
        xs=[None]*len(R)
        for a,b in al:
            if a is not None and b is not None:xs[b]=h[a]['x']
        # fehlende Positionen interpolieren
        known=[k for k in range(len(R)) if xs[k] is not None]
        for k in range(len(R)):
            if xs[k] is None:
                lo=max([q for q in known if q<k],default=None);hi=min([q for q in known if q>k],default=None)
                if lo is not None and hi is not None:xs[k]=xs[lo]+(xs[hi]-xs[lo])*(k-lo)/(hi-lo)
                elif lo is not None:xs[k]=xs[lo]+(k-lo)*1.6*sp
                else:xs[k]=xs[hi]-(hi-k)*1.6*sp
        for k,r in enumerate(R):
            G['notes'].append({'st':si,'x':xs[k]/s,'y':tcY(st,xs[k],r['p'])/s,'p':r['p'],'len':16,'dot':0,'acc':AC[si*per+k],'w':0,'interp':int(k not in known)})
        bars=[i['x'] for i in d['items'] if i['st']==si and i.get('bar')]
        for k in range(16,len(R),16):
            a,b=xs[k-1],xs[k];cand=[x for x in bars if a<x<b]
            bx=cand[0] if cand else a+(b-a)*0.55
            G['bars'].append({'st':si,'x':bx/s,'y':tcY(st,bx,4)/s,'interp':int(not cand)})
        G['bars'].append({'st':si,'x':st['x1']/s,'y':tcY(st,st['x1'],4)/s,'interp':1})
    G['sp']=float(np.median(sps))/s
    for t in d['tsigs']:G['tsigs'].append({'st':t['st'],'x':t['x']/s,'y':tcY(d['staves'][t['st']],t['x'],4)/s,'c':3})
    return G,d,s
def snap(G,imgf):
    g=cv2.imread(imgf,0).astype(np.float32)
    bw=(cv2.adaptiveThreshold(g.astype(np.uint8),255,cv2.ADAPTIVE_THRESH_MEAN_C,cv2.THRESH_BINARY_INV,51,15)>0).astype(np.float32)
    ii=cv2.integral(bw);sp=G['sp']
    def fill(x,y,w,h):
        x0,x1,y0,y1=int(max(0,x-w/2)),int(min(bw.shape[1]-1,x+w/2)),int(max(0,y-h/2)),int(min(bw.shape[0]-1,y+h/2))
        if x1<=x0 or y1<=y0:return 0
        return (ii[y1,x1]-ii[y0,x1]-ii[y1,x0]+ii[y0,x0])/((x1-x0)*(y1-y0))
    for n in G['notes']:
        if not n['interp']:continue
        best=(fill(n['x'],n['y'],1.1*sp,0.7*sp),n['x'],n['y'])
        for dx in np.arange(-1.5*sp,1.5*sp,1):
            for dy in np.arange(-0.4*sp,0.41*sp,1):
                f=fill(n['x']+dx,n['y']+dy,1.1*sp,0.7*sp)
                if f>best[0]+0.02:best=(f,n['x']+dx,n['y']+dy)
        n['fill']=round(float(best[0]),2);n['x'],n['y']=float(best[1]),float(best[2])
def overlay(G,imgf,out):
    im=cv2.imread(imgf)
    for st in G['staves']:
        for k in range(5):
            pts=np.array([c[k] for c in st['pts']],np.int32);cv2.polylines(im,[pts],False,(255,160,0),1)
    for n in G['notes']:
        col=(0,0,255) if n['interp'] else (0,170,0)
        cv2.circle(im,(int(n['x']),int(n['y'])),int(G['sp']*0.55),col,2)
        if n['acc']:cv2.putText(im,n['acc'],(int(n['x']-G['sp']*2),int(n['y']+4)),0,0.6,(200,0,200),2)
    for b in G['bars']:
        cv2.line(im,(int(b['x']),int(b['y']-3*G['sp'])),(int(b['x']),int(b['y']+3*G['sp'])),(0,0,255) if b['interp'] else (0,170,0),2)
    cv2.imwrite(out,im)
if __name__=='__main__':
    for f,s0 in [('p144a',0),('p144b',0),('p145a',160),('p145b',160)]:
        G,d,s=build(f+'.det.json',s0)
        snap(G,f+'.jpg');json.dump(G,open(f+'.gt.json','w'))
        overlay(G,f+'.jpg',f+'.ov.jpg')
        print(f,'Noten',len(G['notes']),'interpoliert',sum(n['interp'] for n in G['notes']),'Vorz',[ (n['st'],round(n['x']),n['acc']) for n in G['notes'] if n['acc']])
