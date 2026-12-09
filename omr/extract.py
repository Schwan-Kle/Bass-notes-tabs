"""Trainingsausschnitte erzeugen: echte App-Vorverarbeitung (Browser) + Grundwahrheit.
python3 extract.py SRCDIR OUT.npz [START END]
Speichert je Netz: X (uint8, N x 48 x 16), Labels.
"""
import sys, os, json, glob, base64, random
import numpy as np, cv2
from harness import Harness
from evaluate import tcG, tcY, tcSp, match_staves

NNW, NNH = 16, 48


def ink_ii(G, W, H, rad):
    g = G.reshape(H, W).astype(np.float64)
    GI = np.zeros((H + 1, W + 1)); GI[1:, 1:] = g.cumsum(0).cumsum(1)
    ys = np.arange(H); xs = np.arange(W)
    y0 = np.maximum(0, ys - rad); y1 = np.minimum(H, ys + rad + 1)
    x0 = np.maximum(0, xs - rad); x1 = np.minimum(W, xs + rad + 1)
    S = GI[y1][:, x1] - GI[y0][:, x1] - GI[y1][:, x0] + GI[y0][:, x0]
    A = (y1 - y0)[:, None] * (x1 - x0)[None, :]
    m = S / A
    ink = np.clip(1 - g / np.maximum(20, m), 0, 1)
    II = np.zeros((H + 1, W + 1)); II[1:, 1:] = ink.cumsum(0).cumsum(1)
    return II


def jround(v):
    return np.floor(v + 0.5).astype(np.int64)


def patch(II, W, H, cx, cy, sp):
    cw, ch = 3 * sp / NNW, 10 * sp / NNH
    yc = cy + (np.arange(NNH) - (NNH - 1) / 2) * ch
    xc = cx + (np.arange(NNW) - (NNW - 1) / 2) * cw
    ya = jround(yc - ch / 2); yb = np.maximum(jround(yc + ch / 2), ya + 1)
    y0 = np.clip(ya, 0, H); y1 = np.clip(yb, 0, H)
    xa = jround(xc - cw / 2); xb = np.maximum(jround(xc + cw / 2), xa + 1)
    x0 = np.clip(xa, 0, W); x1 = np.clip(xb, 0, W)
    S = II[y1][:, x1] - II[y0][:, x1] - II[y1][:, x0] + II[y0][:, x0]
    A = (y1 - y0)[:, None] * (x1 - x0)[None, :]
    with np.errstate(invalid="ignore", divide="ignore"):
        out = np.where(A > 0, S / np.maximum(A, 1), 0)
    return out


LENI = {1: 0, 2: 1, 4: 2, 8: 3, 16: 4}


def process(H, fj, rng, aug=True):
    gt = json.load(open(fj))
    jpg = open(fj[:-5] + ".jpg", "rb").read()
    w0 = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_GRAYSCALE).shape[1]
    r = H.run(jpg, full=False, exportG=True)
    if "err" in r: return None
    W, Hh = r["W"], r["H"]; s = W / w0
    G = np.frombuffer(base64.b64decode(r["G"]), np.uint8)
    II = ink_ii(G, W, Hh, r["rad"])
    st = r["staves"]
    m = match_staves(gt, st, s)
    inv = {}
    for g, a in m.items(): inv.setdefault(a, []).append(g)
    P1, L1 = [], []  # Netz 1: Klasse, Länge, Punkt, Maske
    for c in r["cands"]:
        if c["st"] not in inv: continue
        gs = set(inv[c["st"]]); sp = c["sp"]
        cls, li, dt, mk, dd = 0, 0, 0, 0, 999
        if c["kind"] == "h":
            for n in gt["notes"]:
                d = abs(n["x"] * s - c["x"]) / sp
                if n["st"] in gs and d < 0.6 and n["p"] == c["p"] and d < dd:
                    cls, li, dt, mk, dd = 1, LENI[n["len"]], n["dot"], 1, d
        elif c["kind"] == "b":
            for n in gt["bars"]:
                d = abs(n["x"] * s - c["x"]) / sp
                if n["st"] in gs and d < 0.8 and d < dd: cls, dd = 2, d
        else:
            for n in gt["rests"]:
                d = abs(n["x"] * s - c["x"]) / sp
                if n["st"] in gs and d < 1.0 and d < dd:
                    cls, li, dt, mk, dd = 3, LENI[n["len"]], n["dot"], 1, d
        di = int(min(dd, 9.99) * 100)
        P1.append(patch(II, W, Hh, c["x"], c["y"], sp)); L1.append((cls, li, dt, mk, di))
        if aug and (cls > 0 or rng.random() < 0.15):  # verschobene Kopie
            dx, dy = rng.uniform(-0.1, 0.1) * sp, rng.uniform(-0.1, 0.1) * sp
            # Abstand zum Ziel nach Verschiebung (Vorzeichen unbekannt: konservativ addieren)
            di2 = int(min(dd + abs(dx) / sp, 9.99) * 100) if cls else di
            P1.append(patch(II, W, Hh, c["x"] + dx, c["y"] + dy, sp * rng.uniform(0.94, 1.06))); L1.append((cls, li, dt, mk, di2))
    # Netz 2: Vorzeichen
    P2, L2 = [], []
    def pof(S, x, y):
        top, bot, sp = tcG(S, x); return int(round((bot - y) / (sp / 2)))
    for si, gl in inv.items():
        S = st[si]; sp = tcSp(S); gs = set(gl)
        accs = [(a["x"] * s, pof(S, a["x"] * s, a["y"] * s), a["t"]) for a in gt["accs"] + gt["keys"] if a["st"] in gs]
        for x, p, t in accs:
            for k in range(3 if aug else 1):
                dx = rng.uniform(-0.15, 0.15) * sp if k else 0
                dy = rng.uniform(-0.1, 0.1) * sp if k else 0
                P2.append(patch(II, W, Hh, x + dx, tcY(S, x + dx, p) + dy, sp)); L2.append(t)
        ign = [(a["x"] * s, pof(S, a["x"] * s, a["y"] * s)) for a in gt.get("ign", []) if a["st"] in gs]
        def neg(x, p):
            if any(abs(x - ax) < 0.4 * sp and abs(p - ap) <= 1 for ax, ap, _ in accs): return
            if any(abs(x - ax) < 0.8 * sp and abs(p - ap) <= 2 for ax, ap in ign): return  # unsichere Stelle (Fingersatz, Warnvorzeichen)
            P2.append(patch(II, W, Hh, x, tcY(S, x, p), sp)); L2.append(0)
        for n in gt["notes"]:
            if n["st"] not in gs: continue
            nx = n["x"] * s
            for x in np.arange(nx - 0.9 * sp, nx - 3.0 * sp, -0.3 * sp):
                if rng.random() < 0.5: neg(x + rng.uniform(-0.1, 0.1) * sp, n["p"])
            if rng.random() < 0.3: neg(nx + rng.uniform(-0.3, 0.3) * sp, n["p"])  # auf dem Kopf selbst
        for x in np.arange(S["x0"] + 0.5 * sp, S["x0"] + 14 * sp, 0.2 * sp):
            if rng.random() < 0.25: neg(x, rng.choice([6, 3, 7, 4, 1, 5, 2, 0, 8, -1]))
        for _ in range(20):
            neg(rng.uniform(S["x0"], S["x1"]), rng.randint(-4, 12))
    # Netz 3: Taktangaben
    P3, L3 = [], []
    for si, gl in inv.items():
        S = st[si]; sp = tcSp(S); gs = set(gl)
        tss = [(a["x"] * s, a["c"]) for a in gt["tsigs"] if a["st"] in gs]
        for x, c in tss:
            for k in range(4 if aug else 1):
                dx = rng.uniform(-0.2, 0.2) * sp if k else 0
                P3.append(patch(II, W, Hh, x + dx, tcY(S, x + dx, 4) + (rng.uniform(-0.1, 0.1) * sp if k else 0), sp)); L3.append(c)
        def negt(x):
            if any(abs(x - tx) < 0.6 * sp for tx, _ in tss): return
            P3.append(patch(II, W, Hh, x, tcY(S, x, 4), sp)); L3.append(0)
        for x in np.arange(S["x0"] + 1.0 * sp, S["x0"] + 16 * sp, 0.25 * sp):
            if rng.random() < 0.5: negt(x)
        for b in gt["bars"]:
            if b["st"] not in gs: continue
            for x in np.arange(b["x"] * s + 0.5 * sp, b["x"] * s + 2.7 * sp, 0.25 * sp): negt(x)
    f8 = lambda P: (np.clip(np.array(P), 0, 1) * 255 + 0.5).astype(np.uint8) if P else np.zeros((0, NNH, NNW), np.uint8)
    return (f8(P1), np.array(L1, np.int16).reshape(-1, 5)), (f8(P2), np.array(L2, np.int8)), (f8(P3), np.array(L3, np.int8))


if __name__ == "__main__":
    src, out = sys.argv[1], sys.argv[2]
    files = sorted(glob.glob(os.path.join(src, "*.json")))
    if len(sys.argv) > 4: files = files[int(sys.argv[3]):int(sys.argv[4])]
    H = Harness()
    rng = random.Random(hash(out) & 0xffff)
    acc = [[[], []] for _ in range(3)]
    for i, fj in enumerate(files):
        try:
            res = process(H, fj, rng, aug=not os.path.basename(out).startswith("val"))
        except Exception as e:
            print("Fehler", fj, e); continue
        if res is None: continue
        for k in range(3):
            acc[k][0].append(res[k][0]); acc[k][1].append(res[k][1])
        if i % 20 == 0: print(i, flush=True)
    np.savez_compressed(out, **{"X%d" % k: np.concatenate(acc[k][0]) for k in range(3)}, **{"Y%d" % k: np.concatenate(acc[k][1]) for k in range(3)})
    print("fertig", [np.concatenate(acc[k][1]).shape for k in range(3)])
