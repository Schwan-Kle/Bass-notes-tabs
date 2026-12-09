# Eigene Testseiten (älteres Format aus /home/claude/omr) in das Format von gen.py umwandeln: python3 conv_eigen.py QUELLE ZIEL
# Eigene Seiten (aug-Format) -> GT-Format von omr/gen.py
import json,sys,glob,os,shutil,numpy as np
src,dst=sys.argv[1],sys.argv[2];os.makedirs(dst,exist_ok=True)
SC={'2/4':1,'3/4':2,'4/4':3,'C':3,'6/8':4,'5/4':5,'2/2':6,'C|':6}
KS={1:[6,3,7,4,1,5,2],2:[2,5,1,4,0,3,-1]}
CL={'E262':1,'E260':2,'E261':3};AC={'E262':'s','E260':'f','E261':'n'}
n=0
for f in sorted(glob.glob(src+'/*.json')):
    g=json.load(open(f));sp=g['sp']
    segs=[s for s in g['staves'] if len(s)==5]
    # Segmente zu Zeilen zusammenfassen
    def mid(s,x):
        l=s[2];t=(x-l[0])/max(1e-6,l[2]-l[0]);return l[1]+(l[3]-l[1])*t
    segs.sort(key=lambda s:(s[2][1],s[2][0]))
    rows=[]
    for s in sorted(segs,key=lambda s:s[2][0]):
        best=None
        for r in rows:
            last=r[-1]
            if abs(mid(last,last[2][2])-s[2][1])<2*sp and s[2][0]>=last[2][0]:best=r;break
        if best:best.append(s)
        else:rows.append([s])
    rows.sort(key=lambda r:r[0][2][1])
    staves=[]
    for r in rows:
        r.sort(key=lambda s:s[2][0]);x0=r[0][0][0];x1=r[-1][0][2]
        def lineY(k,x):
            for s in r:
                if s[k][0]-1<=x<=s[k][2]+1:t=(x-s[k][0])/max(1e-6,s[k][2]-s[k][0]);return s[k][1]+(s[k][3]-s[k][1])*t
            s=min(r,key=lambda s:min(abs(x-s[k][0]),abs(x-s[k][2])));t=(x-s[k][0])/max(1e-6,s[k][2]-s[k][0]);return s[k][1]+(s[k][3]-s[k][1])*t
        cols=[[[float(x),float(lineY(k,x))] for k in range(5)] for x in np.linspace(x0,x1,9)]
        staves.append({'x0':x0,'x1':x1,'ys':[c[1] for c in cols[0]],'pts':cols,'sp':sp,'_ly':lineY})
    def stof(x,y):
        b,bd=None,1e9
        for i,s in enumerate(staves):
            if x<s['x0']-3*sp:continue
            m=s['_ly'](2,x);d=abs(m-y)
            if d<bd:bd=d;b=i
        return b if bd<12*sp else None
    G={'staves':[],'notes':[],'rests':[],'bars':[],'accs':[],'keys':[],'tsigs':[],'sp':sp,'font':'eigen'}
    for q in g['notes']:
        st=stof(q['x'],q['y'])
        if st is None:continue
        L=q['len'];dot=L in (3,6,12,24);base=int(round(L/1.5)) if dot else int(L)
        if base not in (1,2,4,8,16):continue
        G['notes'].append({'st':st,'x':q['x'],'y':q['y'],'p':q['pos'],'len':base,'dot':int(dot),'acc':AC.get(q.get('ag','')),'w':0})
        if q.get('ag') in CL and q.get('ax') is not None:G['accs'].append({'st':st,'x':q['ax'],'y':q['y'],'t':CL[q['ag']]})
    for q in g.get('rests',[]):
        st=stof(q['x'],q['y'])
        if st is None:continue
        L=q['len'];dot=L in (3,6,12,24);base=int(round(L/1.5)) if dot else int(L)
        if base not in (1,2,4,8,16):continue
        G['rests'].append({'st':st,'x':q['x'],'y':q['y'],'len':base,'dot':int(dot),'full':0})
    for q in g['bars']:
        st=stof(q['x'],q['y'])
        if st is not None:G['bars'].append({'st':st,'x':q['x'],'y':q['y']})
    grp={}
    for q in g.get('keys',[]):
        c=CL.get(q['g'],0)
        if not c:continue
        st=stof(q['x'],q['y'])
        if st is not None:grp.setdefault(st,[]).append((q['x'],c))
    kc=0
    for st,L in grp.items():
        L.sort()
        for i,(x,c) in enumerate(L[:7]):
            y=staves[st]['_ly'](4,x)-KS[c][i]*sp/2;G['keys'].append({'st':st,'x':x,'y':y,'t':c})
        if st==min(grp):kc=len(L[:7])*(1 if L[0][1]==1 else -1)
    G['key']=kc
    ms=g.get('meters',[])
    for i,m in enumerate(ms):
        sig=m['sig']
        if sig=='?':sig=next((q['sig'] for q in ms[i+1:] if q['sig']!='?'),'?')
        c=SC.get(sig,0);st=stof(m['x'],m['y'])
        if st is not None and c:G['tsigs'].append({'st':st,'x':m['x'],'y':m['y'],'c':c})
    for i,s in enumerate(staves):
        xs=[q['x'] for k in ('notes','rests','bars') for q in G[k] if q['st']==i]
        if xs:s['x1']=max(s['x1'],max(xs)+1.0*sp)
        cols=[[[float(x),float(s['_ly'](k,x))] for k in range(5)] for x in np.linspace(s['x0'],s['x1'],9)];s['pts']=cols;s['ys']=[c[1] for c in cols[0]]
    for s in staves:del s['_ly']
    G['staves']=staves
    b=os.path.basename(f)[:-5];json.dump(G,open(os.path.join(dst,b+'.json'),'w'));shutil.copy(f[:-5]+'.jpg',os.path.join(dst,b+'.jpg'));n+=1
print(n)
