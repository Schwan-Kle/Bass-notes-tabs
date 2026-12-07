"""Headless-Chromium mit der echten App: Vorverarbeitung, Kandidaten, Gesamterkennung.
Benutzung als Modul: H = Harness(); r = H.run(jpg_bytes, weights=None, full=True)
"""
import base64, json, os
from playwright.sync_api import sync_playwright

APP = os.environ.get("APP", "/home/claude/omr/test.html")

JS_RUN = r"""
async ({b64, weights, full, exportG}) => {
  const T = window.__T; T.setW(weights);
  const bin = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
  const blob = new Blob([bin], {type: 'image/jpeg'});
  window.__lines = 0;
  T.tcOpen(); T.tcLoad(blob);
  const t0 = Date.now();
  while (true) {
    await new Promise(r => setTimeout(r, 20));
    const TC = T.getTC(); if (window.__lines > 0 && TC.W > 0 && TC.staves) { await new Promise(r => setTimeout(r, 30)); if (T.getTC().W > 0) break; }
    if (Date.now() - t0 > 60000) return {err: 'timeout'};
  }
  const TC = T.getTC();
  const res = {W: TC.W, H: TC.H, rad: TC.rad, inv: TC.inv, staves: JSON.parse(JSON.stringify(TC.staves))};
  if (exportG) { let s = ''; const g = TC.G; for (let i = 0; i < g.length; i += 32768) s += String.fromCharCode.apply(null, g.subarray(i, i + 32768)); res.G = btoa(s); }
  const t1 = Date.now();
  res.cands = T.tcCands().map(q => ({st: q.st, x: q.x, y: q.y, p: q.p, sp: q.sp, kind: q.kind}));
  if (full) {
    const t2 = Date.now();
    T.tcAutoNotes();
    res.ms = Date.now() - t2;
    res.items = JSON.parse(JSON.stringify(TC.items)); res.k = TC.k; res.tsigs = JSON.parse(JSON.stringify(TC.tsigs || []));
    res.stavesAfter = JSON.parse(JSON.stringify(TC.staves));
  }
  T.tcClose();
  return res;
}
"""


class Harness:
    def __init__(self):
        self.pw = sync_playwright().start()
        self.br = self.pw.chromium.launch(args=["--allow-file-access-from-files"])
        self.pg = self.br.new_page(viewport={"width": 1200, "height": 900})
        self.pg.on("pageerror", lambda e: print("JS-Fehler:", e))
        self.pg.goto("file://" + APP)
        self.pg.wait_for_timeout(800)

    def run(self, jpg, weights=None, full=True, exportG=False):
        return self.pg.evaluate(JS_RUN, {"b64": base64.b64encode(jpg).decode(), "weights": weights, "full": full, "exportG": exportG})

    def close(self):
        self.br.close(); self.pw.stop()


if __name__ == "__main__":
    import sys, time
    H = Harness()
    t = time.time()
    r = H.run(open(sys.argv[1], "rb").read())
    print(time.time() - t, {k: (len(v) if isinstance(v, (list, str)) else v) for k, v in r.items()})
    print(r.get("items", [])[:5], r.get("k"), r.get("tsigs"))
