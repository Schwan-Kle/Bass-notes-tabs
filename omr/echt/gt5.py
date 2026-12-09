import json,sys,cv2,numpy as np
sys.path.insert(0,'/home/claude/bass-notes-tabs/omr')
from evaluate import tcY,tcG
from trace import binimg,trace
import mkgt
ref=json.load(open('ref.json'))
PAGES={'p144a':[[0,1],[2,3],[4,5],[6,7],[8,9]],'p144b':[[0,1],[2,3],[4,5],[6,7],[8,9]],
 'p145a':[[10,11],[12,13],[14,15],[16,17],[18,19]],'p145b':[[10,11],[12,13],[14,15],[16,17],[18,19]],
 'p146':[[20,21],[22,23],[24,25],[26,27],[28,29]],'p147':[[30,31],[32,33,34],[35,36],[37,38],[39,40,41]]}
NAT=[0,2,4,5,7,9,11]
def natmidi(p):i=p+18;return (i//7+1)*12+NAT[i%7]
def LEN(ql):return {0.25:(1,0),0.5:(2,0),0.75:(2,1),1.0:(4,0),4.0:(16,0)}.get(ql,(1,0))
def chain(C,R,sp,gap=0.75):
    n,m=len(C),len(R);NEG=-1e9;g=np.full((m,n),NEG);back={};xs=np.array([c[0] for c in C])
    for j in range(m):
        for i in range(n):
            ok=C[i][1] in R[j]['alts'];octv=abs(C[i][1]-R[j]['p'])==7 and C[i][2]>2
            if not ok and not octv:continue
            best=-0.6*j;bk=None;lim=np.searchsorted(xs,xs[i]-gap*sp)
            for jj in range(j):
                if lim==0:break
                k=int(np.argmax(g[jj,:lim]));v=g[jj,k]
                if v<=NEG/2:continue
                v-=0.6*(j-jj-1)
                if v>best:best=v;bk=(jj,k)
            g[j,i]=best+C[i][2]*(1 if ok else 0.7);back[(j,i)]=bk
    bestv,bj,bi=NEG,None,None
    for j in range(m):
        i=int(np.argmax(g[j]));v=g[j,i]-0.6*(m-1-j)
        if v>bestv:bestv,bj,bi=v,j,i
    res=[None]*m;cur=(bj,bi) if bj is not None else None
    while cur:res[cur[0]]=cur[1];cur=back.get(cur)
    return res
def build(f):
    d=json.load(open(f+'.det.json'));w0=cv2.imread(f+'.jpg',0).shape[1];s=d['W']/w0
    bw=binimg(f+'.jpg');bwf=bw.astype(np.float32);ii=cv2.integral(bwf);Hh,Ww=bw.shape
    def fill(x,y,w,h):
        a,b,c,e=int(max(0,x-w/2)),int(min(Ww-1,x+w/2)),int(max(0,y-h/2)),int(min(Hh-1,y+h/2))
        return 0 if b<=a or e<=c else (ii[e,b]-ii[c,b]-ii[e,a]+ii[c,a])/((b-a)*(e-c))
    G={'staves':[],'notes':[],'rests':[],'bars':[],'accs':[],'keys':[],'tsigs':[],'key':1,'font':'foto','sp':0}
    sps=[tcG(st,(st['x0']+st['x1'])/2)[2]/s for st in d['staves']];sp0=float(np.median(sps));G['sp']=sp0
    for si,st in enumerate(d['staves']):
        if si>=len(PAGES[f]):break
        bars=PAGES[f][si];R=[r for r in ref if r['bar'] in bars]
        xc=(st['x0']+st['x1'])/2;ys0=[tcY(st,xc,p)/s for p in (8,6,4,2,0)]
        xs,Y=trace(bw,ys0,xc/s,sp0);xs=np.array(xs)
        def LN(x):
            i=int(np.clip(np.searchsorted(xs,x),0,len(xs)-1));return Y[i][0],Y[i][4]
        def ygt(x,p):top,bot=LN(x);return bot-p*(bot-top)/8
        pts=[[[float(xs[i]),float(Y[i][k])] for k in range(5)] for i in np.linspace(0,len(xs)-1,13).astype(int)]
        G['staves'].append({'x0':float(xs[0]),'x1':float(xs[-1]),'pts':pts,'ys':[q[1] for q in pts[0]]})
        det=[(i['x'],i['p']) for i in d['items'] if i['st']==si and not i.get('bar') and not i.get('rest')]
        def headq(xo,p):
            top,bot=LN(xo);spl=(bot-top)/4;y=ygt(xo,p);return max(fill(xo,y+dy,1.0*spl,0.6*spl) for dy in (-0.15*spl,0,0.15*spl))
        C=[]
        for c in d['cands']:
            if c['st']!=si or c['kind']!='h':continue
            isd=any(abs(c['x']-x)<0.3*c['sp'] and p==c['p'] for x,p in det)
            C.append((c['x'],c['p'],2.5 if isd else (1.0 if headq(c['x']/s,c['p'])>=0.75 else 0.1)))
        for x,p in det:
            if not any(abs(x-c[0])<0.3*sp0*s and p==c[1] for c in C):C.append((x,p,2.5))
        a0,a1=st['x0']/s,st['x1']/s;Ps=set()
        for r in R:Ps|=set(r['alts'])
        for xo in np.arange(xs[0]+2.5*sp0,xs[-1],1.0):
            if a0+0.5*sp0<xo<a1-0.5*sp0:continue
            for p in Ps:
                if headq(xo,p)>=0.8:C.append((xo*s,p,1.0))
        C.sort();asg=chain(C,R,sps[si]*s)
        xk=[C[a][0]/s if a is not None else None for a in asg]
        known=[k for k in range(len(R)) if xk[k] is not None]
        notes=[]
        for k,r in enumerate(R):
            if xk[k] is None:
                lo=max([q for q in known if q<k],default=None);hi=min([q for q in known if q>k],default=None)
                if lo is not None and hi is not None:x=xk[lo]+(xk[hi]-xk[lo])*(k-lo)/(hi-lo)
                elif lo is not None:x=xk[lo]+(k-lo)*(xs[-1]-xk[lo])/(len(R)-lo)
                elif hi is not None:x=xk[hi]-(hi-k)*(xk[hi]-xs[0]-2.5*sp0)/max(1,hi)
                else:x=xs[0]+(k+1)*(xs[-1]-xs[0])/(len(R)+1)
                p=r['p']
            else:x=xk[k];p=C[asg[k]][1]
            midi=r['midi']+(12 if p-r['p']==7 else -12 if p-r['p']==-7 else 0)
            L,dt=LEN(r['ql'])
            notes.append({'st':si,'x':float(x),'y':float(ygt(x,p)),'p':p,'midi':midi,'len':L,'dot':dt,'acc':None,'w':0,'interp':int(xk[k] is None),'bar':r['bar']})
            for q in r['chord']:
                pq=q['p']
                for x2,p2 in det:
                    if abs(x2/s-x)<0.5*sp0 and abs(p2-pq)==7:pq=p2
                mq=natmidi(q['p'])+0  # Akkordtöne sind Naturtöne in G-Dur außer F
                if q['name'][:-1]=='F#':mq+=1
                mq+=12*((pq-q['p'])//7)
                notes.append({'st':si,'x':float(x),'y':float(ygt(x,pq)),'p':pq,'midi':mq,'len':L,'dot':dt,'acc':None,'w':0,'interp':int(xk[k] is None),'bar':r['bar']})
        # Vorzeichen je Takt
        for b in bars:
            state={}
            for n in [n for n in notes if n['bar']==b]:
                alt=n['midi']-natmidi(n['p']);key=n['p']
                cur=state.get(key,1 if (n['p']+18)%7==3 else 0)
                if alt!=cur:n['acc']={1:'s',-1:'f',0:'n'}.get(alt)
                state[key]=alt
        G['notes']+=notes
        # Taktstriche
        dbars=[i['x']/s for i in d['items'] if i['st']==si and i.get('bar')]
        for b in bars[:-1]:
            A=[n['x'] for n in notes if n['bar']==b];B=[n['x'] for n in notes if n['bar']==b+1]
            a,c=max(A),min(B);cand=[x for x in dbars if a<x<c]
            bx=cand[0] if cand else a+(c-a)*0.5
            G['bars'].append({'st':si,'x':float(bx),'y':float(ygt(bx,4)),'interp':int(not cand)})
        xe=float(max(xs[-1],max(n['x'] for n in notes)+1.0*sp0))
        rb=[x for x in dbars if x>max(n['x'] for n in notes)]
        if rb:xe=float(min(rb))
        G['staves'][-1]['x1']=max(G['staves'][-1]['x1'],xe)
        G['bars'].append({'st':si,'x':xe,'y':float(ygt(min(xe,xs[-1]),4)),'interp':int(not rb)})
        # Ignorierzonen fuer Vorzeichen-Negative: links von Noten ohne GT-Vorzeichen, wo Tinte ist (Fingersatz, Warnvorzeichen)
        G.setdefault('ign',[])
        for n in notes:
            if n['acc']:continue
            top,bot=LN(n['x']);spl=(bot-top)/4
            if max(fill(x,n['y'],0.6*spl,1.4*spl) for x in np.arange(n['x']-2.0*spl,n['x']-0.9*spl,2.0))>0.3:G['ign'].append({'st':si,'x':float(n['x']-1.4*spl),'y':n['y']})
        # Vorzeichen-Positionen
        for n in notes:
            if not n['acc']:continue
            top,bot=LN(n['x']);spl=(bot-top)/4;xx=np.arange(n['x']-2.3*spl,n['x']-0.9*spl,1.0)
            v=[fill(x,n['y'],0.6*spl,1.6*spl) for x in xx];G['accs'].append({'st':si,'x':float(xx[int(np.argmax(v))]),'y':n['y'],'t':{'s':1,'f':2,'n':3}[n['acc']]})
        top,bot=LN(xs[0]+3*sp0);spl=(bot-top)/4;y=bot-6*spl/2;xx=np.arange(xs[0]+2.0*spl,xs[0]+5.5*spl,1.0)
        v=[fill(x,y,0.6*spl,1.6*spl) for x in xx];k=int(np.argmax(v))
        if v[k]>=0.7:G['keys'].append({'st':si,'x':float(xx[k]),'y':float(y),'t':1})
    FIX={'p147':{'drop_st':[0],'x':{(4,41):1262.0}}}.get(f,{})
    for (st_,bar_),x in FIX.get('x',{}).items():
        for n in G['notes']:
            if n['st']==st_ and n['bar']==bar_:n['x']=x;n['interp']=0
    if FIX.get('drop_st'):
        G['drop']=FIX['drop_st']
    for t in d['tsigs']:
        if t['st']==0 and f.startswith('p144'):G['tsigs'].append({'st':0,'x':t['x']/s,'y':tcY(d['staves'][0],t['x'],4)/s,'c':3})
    return G
def overlay(G,imgf,out):
    mkgt.overlay(G,imgf,out);im=cv2.imread(out)
    for a in G['accs']+G['keys']:cv2.rectangle(im,(int(a['x']-6),int(a['y']-12)),(int(a['x']+6),int(a['y']+12)),(255,0,255),2)
    cv2.imwrite(out,im)
if __name__=='__main__':
    for f in sys.argv[1:]:
        G=build(f);json.dump(G,open(f+'.gt.json','w'));overlay(G,f+'.jpg',f+'.ov.jpg')
        im=cv2.imread(f+'.ov.jpg');h=im.shape[0]
        for i in range(3):cv2.imwrite('%s_v%d.jpg'%(f,i),im[i*h//3:(i+1)*h//3])
        print(f,'Noten',len(G['notes']),'unsicher',[sum(n['interp'] for n in G['notes'] if n['st']==i) for i in range(5)],'Vorz',len(G['accs']),'Tonart',len(G['keys']))
