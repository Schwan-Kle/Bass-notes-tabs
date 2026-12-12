import json,sys,glob
ref=json.load(open('/home/claude/work/ref_midi.json'))
def seq(r):
    mids=r['mids'];its=r['items3'];idx=sorted([i for i in range(len(its)) if not its[i].get('bar') and not its[i].get('rest') and str(i) in mids],key=lambda i:(its[i]['st'],its[i]['x']))
    S=[];last=None
    for i in idx:
        it=its[i]
        if last is not None and its[last]['st']==it['st'] and abs(its[last]['x']-it['x'])<8: 
            continue
        S.append(mids[str(i)]+12);last=i
    return S
def sw(S,R):
    # lokale Ausrichtung nach Tonklasse; Treffer = gleiche Tonklasse
    n,m=len(S),len(R);H=[[0]*(m+1) for _ in range(n+1)];best=(0,0,0)
    for i in range(1,n+1):
        for j in range(1,m+1):
            d=H[i-1][j-1]+(2 if S[i-1]%12==R[j-1]%12 else -1);v=max(0,d,H[i-1][j]-1,H[i][j-1]-1);H[i][j]=v
            if v>best[0]:best=(v,i,j)
    i,j=best[1],best[2];pc=ex=0;al=0
    while i>0 and j>0 and H[i][j]>0:
        if H[i][j]==H[i-1][j-1]+(2 if S[i-1]%12==R[j-1]%12 else -1):
            if S[i-1]%12==R[j-1]%12:pc+=1
            if S[i-1]==R[j-1]:ex+=1
            i-=1;j-=1
        elif H[i][j]==H[i-1][j]-1:i-=1
        else:j-=1
    return pc,ex
tot=[0,0,0]
for f in sys.argv[1:]:
    r=json.load(open(f));S=seq(r);pc,ex=sw(S,ref);tot[0]+=len(S);tot[1]+=pc;tot[2]+=ex
    print(f.split('/')[-1][:20],len(S),'Tonklasse',pc,'exakt',ex)
print('gesamt',tot,'Tonklasse %.1f%%'%(100*tot[1]/tot[0]))
