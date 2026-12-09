from music21 import converter,pitch
import json
s=converter.parse('/home/claude/src/JohaNN/bach_suites/bwv1007_01.mid')
STEP={'C':0,'D':1,'E':2,'F':3,'G':4,'A':5,'B':6}
def pp(p):return p.octave*7+STEP[p.step]-18
ev=[]
for n in s.recurse().notes:
    off=float(n.getOffsetInHierarchy(s));ps=sorted(n.pitches,key=lambda q:q.midi)
    ev.append((off,ps,float(n.quarterLength)))
ev.sort(key=lambda e:(e[0],e[1][0].midi))
out=[]
for off,ps,ql in ev:
    p=ps[0];alts=[]
    if p.alter<0:alts=[pp(p)];p=p.getEnharmonic()  # Standard: Kreuz, Be-Schreibung als Alternative
    alts=[pp(p)]+alts
    out.append({'p':pp(p),'alts':alts,'name':p.nameWithOctave,'midi':p.midi,'off':off,'bar':int((off-4)//4),'ql':ql,'chord':[{'p':pp(q),'name':q.nameWithOctave} for q in ps[1:]]})
json.dump(out,open('ref.json','w'))
import collections
print(len(out),collections.Counter(o['bar'] for o in out).most_common()[-5:])
print([ (i,o['bar']) for i,o in enumerate(out) if o['ql']!=0.25])
print('Taktanfänge',[i for i,o in enumerate(out) if i==0 or o['bar']!=out[i-1]['bar']][:45])
