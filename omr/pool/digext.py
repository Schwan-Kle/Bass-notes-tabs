import sys,json,os,glob,base64,numpy as np,cv2
os.environ.setdefault('APP','/home/claude/work/test.html');sys.path.insert(0,'/home/claude/bass-notes-tabs/omr')
from harness import Harness,JS_RUN
src,out=sys.argv[1],sys.argv[2];files=sorted(glob.glob(src+'/*.json'))
if len(sys.argv)>4:files=files[int(sys.argv[3]):int(sys.argv[4])]
H=Harness()
js=JS_RUN.replace("T.tcClose();","res.tabs=T.ev('tcTabAll()');res.pat=T.ev('TC.tabs.map(function(tb){return tb.comps.map(function(c){var g=tcTabG(tb,c.x);return Array.from(tcPatchD(c.x,c.y,g.s)).map(function(v){return Math.round(v*255)})})})');T.tcClose();")
X=[];Y=[];st={"gt":0,"hit":0}
for fj in files:
    gt=json.load(open(fj))
    if not gt.get("digits"):continue
    jpg=open(fj[:-5]+".jpg","rb").read();w0=cv2.imdecode(np.frombuffer(jpg,np.uint8),0).shape[1]
    r=H.pg.evaluate(js,{"b64":base64.b64encode(jpg).decode(),"weights":None,"full":False,"exportG":False})
    if r.get("err"):continue
    s=r["W"]/w0;D=[dict(d,x=d["x"]*s,y=d["y"]*s) for d in gt["digits"]];st["gt"]+=len(D)
    for tb,pats in zip(r["tabs"],r["pat"]):
        an=tb["an"];sv=np.interp
        for c,p in zip(tb["comps"],pats):
            t=sv(c["x"],[a["x"] for a in an],[a["t"] for a in an]);b=sv(c["x"],[a["x"] for a in an],[a["b"] for a in an]);ss=(b-t)/(tb["n"]-1)
            best=None
            for d in D:
                dx=abs(d["x"]-c["x"]);dy=abs(d["y"]-c["y"])
                if dx<0.9*ss and dy<0.5*ss and (best is None or dx<best[0]):best=(dx,d)
            if best is None:lab=10
            else:
                d=best[1];f=str(d["f"])
                if len(f)==1:lab=int(f) if best[0]<0.45*ss else 10
                else:lab=int(f[0]) if c["x"]<d["x"] else int(f[1])
                if lab<10:st["hit"]+=1
            X.append(np.array(p,np.uint8).reshape(16,16));Y.append(lab)
    print(fj,len(Y),flush=True)
np.savez_compressed(out,X=np.array(X),y=np.array(Y));print(st,np.bincount(Y,minlength=11))
