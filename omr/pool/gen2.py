"""Trainingsseiten aus gemeinfreien CC0-Stücken (Pool aus pool.py) im Stil von gen.py, dazu:
Fingersätze, Bögen, Tab-Zeile mit Bundzahlen unter der Notenzeile (Grundwahrheit für das Ziffern-Netz), tiefe Lagen mit Hilfslinien.
Aufruf: python3 gen2.py POOL.json OUTDIR START N [--clean]"""
import sys,os,json,random,re,glob
import numpy as np,cv2,verovio,cairosvg
sys.path.insert(0,"/home/claude/bass-notes-tabs/omr");import gen
from PIL import Image,ImageDraw,ImageFont
PN="cdefgab";DUR=gen.DUR
TSC={"2/4":1,"3/4":2,"4/4":3,"6/8":4,"5/4":5,"2/2":6}
KEYALT=lambda ks:{s:(1 if ks>0 else -1) for s in ([3,0,4,1,5,2,6][:ks] if ks>0 else [6,2,5,1,4,0,3][:-ks])}
TABFONTS=[f for f in json.load(open("/home/claude/work/dig_fonts.json"))]
OPEN={4:[43,38,33,28],5:[43,38,33,28,23]}
SIXT=0.0
PAT=[[0,4,9,7],[0,2,4,2],[0,4,7,4],[0,7,4,7],[0,-3,2,4],[0,5,9,5],[0,2,0,-1],[0,4,2,4],[0,9,7,5],[0,-1,0,2]]
def sixteenths(rng,m):
    """Takt in Sechzehntel-Läufe/Brechungen umschreiben (wie Cello-Suiten): Tonhöhen vom Original, Rhythmus 16tel."""
    num,den=map(int,m["ts"].split("/"));steps=num*16//den;bases=[];t=0
    for e in m["ev"]:
        if "ps" in e:
            for q in range(e["l"]):bases.append(e["ps"][0])
        else:
            for q in range(e["l"]):bases.append(bases[-1] if bases else None)
    first=next((b for b in bases if b),None)
    if first is None:return m
    ev=[];g=0
    while g<steps:
        b=bases[g] or first;pat=rng.choice(PAT);n=min(4,steps-g)
        for q in range(n):ev.append({"l":1,"ps":[[b[0]+pat[q],0]]})
        g+=n
    return {"ts":m["ts"],"ks":m["ks"],"ev":ev}
def piece_from_pool(rng,pool):
    for _ in range(50):
        seq=rng.choice(pool)["ms"]
        if len(seq)<4:continue
        n=rng.randint(4,min(14,len(seq)));a=rng.randint(0,len(seq)-n);ms=seq[a:a+n]
        dias=[p[0] for m in ms for e in m["ev"] for p in e.get("ps",[])]
        if not dias:continue
        # Oktave so, dass Bass-typische Lage (geschrieben E2 … ~D4) entsteht; manchmal tief mit Hilfslinien
        sh=0;lo=min(dias)-18;hi=max(dias)-18
        while hi+sh>12:sh-=7
        while lo+sh<-6:sh+=7
        if rng.random()<0.35 and lo+sh-7>=-6 and hi+sh-7>=-2:sh-=7
        if hi+sh>14 or lo+sh<-7:continue
        break
    else:return None
    if rng.random()<SIXT:ms=[sixteenths(rng,m) for m in ms]
    meta={};uid=[0]
    def nid(k):uid[0]+=1;return "%s%d"%(k,uid[0])
    ts0=ms[0]["ts"];ks=ms[0]["ks"];measures=[];tsch={};cur=ts0
    for mi,m in enumerate(ms):
        if m["ts"]!=cur and mi>0:tsch[mi]=(m["ts"],TSC.get(m["ts"],0),None);cur=m["ts"]
        num,den=map(int,m["ts"].split("/"));steps=num*16//den;comp=den==8 and num%3==0;beat=6 if comp else (8 if m["ts"]=="2/2" else 4)
        kalt=KEYALT(m["ks"]);state={};evs=[];t=0
        for e in m["ev"]:
            l=e["l"];dot=1 if l in (3,6,12) else 0;base=l*2//3 if dot else l
            if "ps" not in e:
                i=nid("r");meta[i]={"k":"rest","len":base,"dot":dot};evs.append((t,l,'<rest xml:id="%s" dur="%s"%s/>'%(i,DUR[base],' dots="1"' if dot else ''),base))
            else:
                xs=[];ps=sorted(e["ps"])
                for d,alt in ps:
                    d2=d+sh;oc,s=divmod(d2,7);p=d2-18
                    exp=state.get((s,oc),kalt.get(s,0));acc=None
                    if alt!=exp:acc={1:"s",-1:"f",0:"n",2:"x",-2:"ff"}.get(alt);state[(s,oc)]=alt
                    i=nid("n");meta[i]={"k":"note","p":p,"len":base,"dot":dot,"acc":{"s":"s","f":"f","n":"n"}.get(acc) if acc else None,"midi":12*(oc+1)+[0,2,4,5,7,9,11][s]+alt}
                    xs.append('<note xml:id="%s" pname="%s" oct="%d"%s%s/>'%(i,PN[s],oc,' accid="%s"'%acc if acc else '','' if len(ps)>1 else ' dur="%s"%s'%(DUR[base],' dots="1"' if dot else '')))
                x='<chord dur="%s"%s>%s</chord>'%(DUR[base],' dots="1"' if dot else '',"".join(xs)) if len(ps)>1 else xs[0]
                evs.append((t,l,x,base))
            t+=l
        out=[];i=0
        while i<len(evs):
            t0,l0,x0,b0=evs[i]
            if b0<=2 and '<rest' not in x0:
                bt=t0//beat;j=i;grp=[]
                while j<len(evs) and evs[j][3]<=2 and evs[j][0]//beat==bt and '<rest' not in evs[j][2]:grp.append(evs[j][2]);j+=1
                if len(grp)>=2:out.append("<beam>%s</beam>"%"".join(grp));i=j;continue
            out.append(x0);i+=1
        measures.append(("".join(out),steps))
    return ts0,TSC.get(ts0,0),None,ks,measures,meta,tsch
def extras(rng,mei,meta):
    """Fingersätze und Bögen in die Takte einfügen"""
    ids=[k for k,v in meta.items() if v["k"]=="note"];fp=rng.choice([0,0,0.08,0.2]);add={}
    for i in ids:
        if rng.random()<fp:add.setdefault(i,[]).append('<fing startid="#%s" place="%s">%d</fing>'%(i,rng.choice(["above","above","below"]),rng.randint(0,4)))
    if rng.random()<0.3:
        for k in range(rng.randint(1,4)):
            if len(ids)>3:a=rng.randrange(len(ids)-2);add.setdefault(ids[a],[]).append('<slur startid="#%s" endid="#%s"/>'%(ids[a],ids[a+1]))
    def rep(mm):
        body=mm.group(0);ex="".join(x for i in re.findall(r'xml:id="(n\d+)"',body) for x in add.get(i,[]))
        return body.replace("</measure>",ex+"</measure>")
    return re.sub(r'<measure n="\d+">.*?</measure>',rep,mei,flags=re.S)
def fret_of(rng,m,ns,ref):
    best=None
    for k in range(ns):
        f=m-OPEN[ns][k]
        if 0<=f<=17:
            c=0.6*f+abs(f-ref)+rng.random()*2
            if best is None or c<best[0]:best=(c,k,f)
    return best
def draw_tab(rng,img,gt,sc,meta_notes):
    """Tab-Zeile unter jede Notenzeile zeichnen (vor der Verfremdung). Gibt Ziffern mit Bildkoordinaten (Pixel vor Verfremdung) zurück."""
    H,W=img.shape;pil=Image.fromarray((img*255).astype(np.uint8));dr=ImageDraw.Draw(pil);ns=rng.choice([4,4,4,5]);out=[];tabs=[]
    font=rng.choice(TABFONTS);knock=rng.random()<0.5;lw=max(1,int(rng.uniform(0.04,0.09)*gt["sp_px"]))
    for si,st in enumerate(gt["staves"]):
        sp=(st["ys"][4]-st["ys"][0])/4*sc;s=sp*rng.uniform(1.15,1.6);top=st["ys"][4]*sc+sp*rng.uniform(2.6,4.2);x0,x1=st["x0"]*sc,st["x1"]*sc
        nxt=gt["staves"][si+1]["ys"][0]*sc if si+1<len(gt["staves"]) else H
        if top+(ns-1)*s+0.8*s>nxt-1.5*sp or top+(ns-1)*s+s>H:continue
        for k in range(ns):dr.line([(x0,top+k*s),(x1,top+k*s)],fill=int(rng.uniform(0,90)),width=lw)
        for b in gt["bars"]:
            if b["st"]==si:dr.line([(b["x"]*sc,top),(b["x"]*sc,top+(ns-1)*s)],fill=0,width=max(1,lw))
        dr.line([(x0,top),(x0,top+(ns-1)*s)],fill=0,width=max(1,lw));dr.line([(x1,top),(x1,top+(ns-1)*s)],fill=0,width=max(1,lw))
        if rng.random()<0.5:
            ft=ImageFont.truetype(font,int(s*0.9))
            for k,ch in enumerate("TAB"):dr.text((x0+0.6*s,top+(k+0.5)*s*(ns-1)/3),ch,fill=0,font=ft,anchor="mm")
        ft=ImageFont.truetype(font,max(6,int(s*rng.uniform(0.8,1.0))));ref=rng.randint(0,4);cols={}
        for n in meta_notes:
            if n["st"]!=si:continue
            cols.setdefault(round(n["x"]/3),[]).append(n)
        for key in sorted(cols):
            used=set()
            for n in sorted(cols[key],key=lambda q:q["midi"]):
                r=fret_of(rng,n["midi"],ns,ref)
                if not r or r[1] in used:continue
                _,k,f=r;used.add(k);ref=f if f>0 else ref
                x=n["x"]*sc;y=top+k*s;txt=str(f);bb=dr.textbbox((x,y),txt,font=ft,anchor="mm")
                if knock:dr.rectangle([bb[0]-2,bb[1]-1,bb[2]+2,bb[3]+1],fill=255)
                dr.text((x,y),txt,fill=0,font=ft,anchor="mm");out.append({"st":si,"x":x,"y":y,"f":f,"k":k,"bx0":bb[0],"bx1":bb[2],"h":bb[3]-bb[1]})
        tabs.append({"st":si,"top":top,"s":s,"n":ns,"x0":x0,"x1":x1})
    return np.asarray(pil).astype(np.float32)/255,out,tabs
def render(rng,pool,clean=False):
    piece=piece_from_pool(rng,pool)
    if piece is None:raise RuntimeError("kein Stück")
    mei=extras(rng,gen.build_mei(rng,piece),piece[5])
    tk=verovio.toolkit();font=rng.choice(gen.FONTS) if not clean else rng.choice(["Leipzig","Bravura","Leland"]);tab=rng.random()<0.6
    tk.setOptions({"svgBoundingBoxes":True,"pageWidth":rng.choice([1800,2100,2400,2800]),"pageHeight":60000,"scale":100,"adjustPageHeight":True,"footer":"none","header":"none","font":font,"breaks":"auto",
        "spacingLinear":rng.uniform(0.2,0.35),"spacingNonLinear":rng.uniform(0.5,0.7),"staffLineWidth":rng.uniform(0.1,0.25),"stemWidth":rng.uniform(0.15,0.3),
        "spacingStaff":rng.uniform(6,14),"spacingSystem":rng.uniform(16,22) if tab else rng.uniform(6,14),"pageMarginLeft":50,"pageMarginRight":50,"pageMarginTop":50,"pageMarginBottom":250 if tab else 50})
    tk.loadData(mei);svg=tk.renderToSVG(1);meta=piece[5]
    gt,VW,VH=gen.parse_svg(svg,meta,piece);gen.assign_tsig_classes(gt,piece)
    if not gt["staves"]:raise RuntimeError("keine Zeile")
    sp_units=np.median([(s["ys"][4]-s["ys"][0])/4 for s in gt["staves"]])
    sp_px=rng.uniform(10,24) if clean else rng.choice([rng.uniform(8,14),rng.uniform(12,26)]);sc=sp_px/sp_units;gt["sp_px"]=sp_px
    png=cairosvg.svg2png(bytestring=svg.encode(),output_width=int(VW*sc),output_height=int(VH*sc),background_color="white")
    img=cv2.imdecode(np.frombuffer(png,np.uint8),cv2.IMREAD_GRAYSCALE).astype(np.float32)/255
    # Tonhöhen (für Tab) aus meta an die Noten hängen
    mid=[m["midi"] for i,m in meta.items() if m["k"]=="note"]
    for n in gt["notes"]:
        pass
    notes_m=[]
    for i,m in meta.items():
        if m["k"]!="note":continue
        b=re.search(r'id="bbox-%s"[^>]*>\s*<rect x="(-?\d+)" y="(-?\d+)" height="(\d+)" width="(\d+)"'%i,svg)
        if not b:continue
        tr=re.search(r'class="page-margin" transform="translate\((-?\d+), (-?\d+)\)"',svg);ox,oy=int(tr.group(1)),int(tr.group(2))
        x,y,h,w=map(int,b.groups());cy=y+oy+h/2;si=min(range(len(gt["staves"])),key=lambda k:abs(cy-(gt["staves"][k]["ys"][0]+gt["staves"][k]["ys"][4])/2))
        notes_m.append({"st":si,"x":x+ox+w/2,"midi":m["midi"]})
    digits=[];tabs=[]
    if tab:img,digits,tabs=draw_tab(rng,img,gt,sc,notes_m)
    pts=[]
    def add(x,y):pts.append([x,y]);return len(pts)-1
    for s in gt["staves"]:s["pi"]=[[add((s["x0"]+(s["x1"]-s["x0"])*f)*sc,y*sc) for y in s["ys"]] for f in np.linspace(0,1,9)]
    for key in ("notes","rests","bars","accs","keys","tsigs"):
        for a in gt[key]:a["pi"]=add(a["x"]*sc,a["y"]*sc)
    for d in digits:d["pi"]=add(d["x"],d["y"])
    for t in tabs:t["pi"]=[[add(t["x0"]+(t["x1"]-t["x0"])*f,t["top"]+k*t["s"]) for k in range(t["n"])] for f in np.linspace(0,1,9)]
    pts=np.float32(pts);out,pts=gen.photo(img,pts,rng,clean)
    for s in gt["staves"]:s["pts"]=[[pts[i].tolist() for i in col] for col in s.pop("pi")];s["sp"]=sp_px
    for key in ("notes","rests","bars","accs","keys","tsigs"):
        for a in gt[key]:a["x"],a["y"]=map(float,pts[a.pop("pi")])
    for d in digits:d["x"],d["y"]=map(float,pts[d.pop("pi")])
    for t in tabs:t["pts"]=[[pts[i].tolist() for i in col] for col in t.pop("pi")]
    gt["digits"]=digits;gt["tabs"]=tabs;gt["font"]=font;gt["sp"]=sp_px;gt["src"]="pool"
    return out,gt
if __name__=="__main__":
    pool=json.load(open(sys.argv[1]));SIXT=0.5 if "--sixt" in sys.argv else 0.0;globals()["SIXT"]=SIXT;od,start,n=sys.argv[2],int(sys.argv[3]),int(sys.argv[4]);clean="--clean" in sys.argv;os.makedirs(od,exist_ok=True)
    for i in range(start,start+n):
        rng=random.Random(i*7907+(3 if clean else 5))
        try:img,gt=render(rng,pool,clean)
        except Exception as e:print("Fehler",i,e);continue
        cv2.imwrite(os.path.join(od,"%05d.jpg"%i),img,[cv2.IMWRITE_JPEG_QUALITY,rng.randint(40,92) if not clean else 95]);json.dump(gt,open(os.path.join(od,"%05d.json"%i),"w"))
