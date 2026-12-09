import json,sys
ref=json.load(open('ref.json'));R=[r['p'] for r in ref]
def heads(det):
    h=[i for i in det['items'] if not i.get('bar') and not i.get('rest')]
    h.sort(key=lambda i:(i['st'],i['x']));return h
def local(D,R):
    # Smith-Waterman: Treffer +2, Fehler -1, Lücke -1
    n,m=len(D),len(R);import numpy as np
    S=np.zeros((n+1,m+1),int);B=np.zeros((n+1,m+1),int)
    for i in range(1,n+1):
        for j in range(1,m+1):
            c=[0,S[i-1,j-1]+(2 if D[i-1]==R[j-1] else -1),S[i-1,j]-1,S[i,j-1]-1]
            k=int(np.argmax(c));S[i,j]=c[k];B[i,j]=k
    i,j=np.unravel_index(np.argmax(S),S.shape);pairs=[];ie,je=i,j
    while i>0 and j>0 and S[i,j]>0:
        k=B[i,j]
        if k==1:pairs.append((i-1,j-1));i-=1;j-=1
        elif k==2:i-=1
        else:j-=1
    return pairs[::-1],j,je
if __name__=='__main__':
    for f in sys.argv[1:]:
        d=json.load(open(f));h=heads(d);D=[i['p'] for i in h]
        pairs,j0,j1=local(D,R)
        ok=sum(1 for a,b in pairs if D[a]==R[b])
        print(f,'erkannt',len(h),'Referenz-Abschnitt',j0,j1,'Takte %.1f–%.1f'%(j0/16+1,j1/16),'gleich',ok)
