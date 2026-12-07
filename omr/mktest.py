import sys
src=open(sys.argv[1]).read();lines=src.split("\n")
# letzte Zeile "})();" vor </script> finden
i=max(k for k,l in enumerate(lines) if l.strip()=="</script>")
j=max(k for k in range(i) if lines[k].strip()=="})();")
hook='''window.__T={tcOpen:tcOpen,tcLoad:tcLoad,tcCands:tcCands,tcAutoNotes:tcAutoNotes,tcClose:tcClose,tcPatch:function(x,y,sp){return Array.from(tcPatch(x,y,sp))},getTC:function(){return TC},
O:{P:NNP,A:NNA,T:NNT},setW:function(w){w=w||{};NNP=w.NNP||window.__T.O.P;NNA=w.NNA||window.__T.O.A;NNT=w.NNT||window.__T.O.T;NN=null;NNAL=null;NNTL=null;}};
(function(){var o=tcAutoLines;tcAutoLines=function(){var r=o.apply(this,arguments);window.__lines=(window.__lines||0)+1;return r;};})();'''
lines.insert(j,hook);open(sys.argv[2],"w").write("\n".join(lines))
