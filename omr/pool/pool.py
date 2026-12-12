"""Pool aus gemeinfreien CC0-Partituren (OpenScore String Quartets, OpenScore Lieder, Hauptstimme-Partituren):
Takte im Bassschlüssel als einfache Ereignislisten. Aufruf: python3 pool.py OUT.json N_DATEIEN SEED"""
import sys,json,random,glob,subprocess,os
from music21 import converter,clef,meter,key,note,chord
out,N,seed=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]);rng=random.Random(seed)
def files(repo,pat):
    r=subprocess.run(["git","-C",repo,"ls-tree","-r","--name-only","HEAD"],capture_output=True,text=True).stdout.split("\n")
    return [(repo,f) for f in r if f.endswith(".mxl") and pat(f)]
F=files("src_StringQuartets",lambda f:True)+files("src_Lieder",lambda f:True)+files("src_Hauptstimme",lambda f:not f.endswith("_melody.mxl"))
rng.shuffle(F);STEP="CDEFGAB";BASSN=("cello","violoncello","contrabass","double bass","bass","bassoon","fagott","basso")
pool=[]
for repo,f in F[:N]:
    try:
        subprocess.run(["git","-C",repo,"checkout","-q","HEAD","--",f],check=True)
        s=converter.parse(os.path.join(repo,f))
    except Exception as e:
        print("skip",f,e);continue
    for pt in s.parts:
        nm=(pt.partName or "").lower()
        ms=list(pt.getElementsByClass("Measure"))
        if not ms:continue
        seq=[]
        def flush():
            if len(seq)>=4:pool.append({"src":f,"part":nm,"ms":list(seq)})
            seq.clear()
        for m in ms:
            c=m.getContextByClass(clef.Clef);ts=m.getContextByClass(meter.TimeSignature);ks=m.getContextByClass(key.KeySignature)
            if not isinstance(c,clef.BassClef) or ts is None:flush();continue
            num,den=ts.numerator,ts.denominator;steps=num*16//den
            v=m.voices[0] if m.voices else m
            ev=[];ok=True
            for el in v.notesAndRests:
                if el.duration.isGrace:continue
                if el.duration.tuplets:ok=False;break
                l=el.duration.quarterLength*4
                if l not in (1,2,3,4,6,8,12,16):ok=False;break
                if el.isRest:ev.append({"l":int(l),"r":1});continue
                ps=[p for p in (el.pitches if isinstance(el,chord.Chord) else [el.pitch])][:3]
                ev.append({"l":int(l),"ps":[[p.octave*7+STEP.index(p.step),int(p.alter)] for p in ps]})
            if not ok or not ev or sum(e["l"] for e in ev)!=steps or not any("ps" in e for e in ev):flush();continue
            seq.append({"ts":"%d/%d"%(num,den),"ks":ks.sharps if ks is not None else 0,"ev":ev})
        flush()
    print(len(pool),f,flush=True)
json.dump(pool,open(out,"w"))
