"""Neue Gewichte in index.html einsetzen.
python3 einbauen.py index.html weights.json   (weights.json: {"NNP":{...},"NNA":{...},"NNT":{...}}, fehlende bleiben)
"""
import sys, json, re

src, wf = sys.argv[1], sys.argv[2]
s = open(src).read()
w = json.load(open(wf))
for name in ("NNP", "NNA", "NNT"):
    if name not in w: continue
    P = w[name]
    js = "{sh:%s,s:%s,b:%s,w:\"%s\"}" % (json.dumps(P["sh"], separators=(",", ":")), json.dumps(P["s"], separators=(",", ":")),
                                       json.dumps(P["b"], separators=(",", ":")), P["w"])
    pat = re.compile(r"/\*%s\*/var %s=\{.*?\};/\*%s-ENDE\*/" % (name, name, name))
    assert len(pat.findall(s)) == 1, name
    s = pat.sub(lambda m: "/*%s*/var %s=%s;/*%s-ENDE*/" % (name, name, js, name), s)
open(src, "w").write(s)
print("ok")
