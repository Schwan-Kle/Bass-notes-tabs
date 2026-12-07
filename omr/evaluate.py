"""Gesamterkennung der App gegen die Grundwahrheit messen.
python3 evaluate.py TESTDIR [weights.json]  -> Kennzahlen
"""
import sys, os, json, glob, cv2, numpy as np
from harness import Harness

ACC = {"s": 1, "f": -1, "n": 0}
TSN = [None, "2/4", "3/4", "4/4", "6/8", "5/4", "2/2"]


def tcG(st, x):
    t = max(0, min(1, (x - st["x0"]) / ((st["x1"] - st["x0"]) or 1)))
    top = st["yT0"] + (st["yT1"] - st["yT0"]) * t
    bot = st["yB0"] + (st["yB1"] - st["yB0"]) * t
    cv = st.get("cv")
    if cv and len(cv) > 1:
        i = 0
        while i < len(cv) - 2 and x > cv[i + 1]["x"]: i += 1
        a, b = cv[i], cv[i + 1]
        f = (x - a["x"]) / ((b["x"] - a["x"]) or 1)
        if x < a["x"] and i == 0: f = max(f, -1)
        if x > b["x"]: f = min(f, 2)
        top += a["dt"] + (b["dt"] - a["dt"]) * f
        bot += a["db"] + (b["db"] - a["db"]) * f
    return top, bot, (bot - top) / 4


def tcY(st, x, p):
    top, bot, sp = tcG(st, x)
    return bot - p * sp / 2


def tcSp(st):
    return ((st["yB0"] - st["yT0"]) + (st["yB1"] - st["yT1"])) / 8


def gt_mid(gs, x, s):
    """Mittellinie der GT-Zeile bei x (App-Koordinaten)."""
    cols = gs["pts"]
    xs = [c[2][0] * s for c in cols]
    ys = [c[2][1] * s for c in cols]
    return float(np.interp(x, xs, ys)), (xs[0], xs[-1])


def match_staves(gt, staves, s):
    """Zuordnung GT-Zeile -> App-Zeile (Index) über die Mittellinie."""
    m = {}
    for gi, gs in enumerate(gt["staves"]):
        best, bi = 1e9, None
        for si, st in enumerate(staves):
            sp = tcSp(st)
            xm = (max(st["x0"], gs["pts"][0][2][0] * s) + min(st["x1"], gs["pts"][-1][2][0] * s)) / 2
            gy, (gx0, gx1) = gt_mid(gs, xm, s)
            if xm < gx0 - sp or xm > gx1 + sp: continue
            d = abs(tcY(st, xm, 4) - gy)
            if d < best: best, bi = d, si
        if bi is not None and best < 1.5 * gt["sp"] * s:
            m[gi] = bi
    return m


def score(gt, r, s, acc):
    st = r["stavesAfter"]
    m = match_staves(gt, st, s)
    acc["staves_gt"] += len(gt["staves"]); acc["staves_ok"] += len(m)
    items = r["items"]
    used = set()
    def find(si, x, pred, tol):
        best, bk = 1e9, None
        for k, it in enumerate(items):
            if k in used or it["st"] != si or not pred(it): continue
            d = abs(it["x"] - x)
            if d < tol and d < best: best, bk = d, k
        return bk
    for n in gt["notes"]:
        if n["st"] not in m: acc["head_nost"] += 1; continue
        si = m[n["st"]]; sp = tcSp(st[si])
        k = find(si, n["x"] * s, lambda it, p=n["p"]: not it.get("bar") and not it.get("rest") and it["p"] == p, 0.6 * sp)
        if k is None: acc["head_fn"] += 1; continue
        used.add(k); it = items[k]
        acc["head_tp"] += 1
        acc["len_ok"] += int(it["len"] == n["len"] and it["dot"] == n["dot"])
        if n["acc"]:
            acc["acc_n"] += 1; acc["acc_ok"] += int(it.get("acc") == ACC[n["acc"]])
        else:
            acc["acc_fp"] += int(it.get("acc") is not None and it.get("acc") is not False)
    for n in gt["rests"]:
        if n["st"] not in m: acc["rest_nost"] += 1; continue
        si = m[n["st"]]; sp = tcSp(st[si])
        k = find(si, n["x"] * s, lambda it: it.get("rest"), 0.8 * sp)
        if k is None: acc["rest_fn"] += 1; continue
        used.add(k); acc["rest_tp"] += 1
        acc["rlen_ok"] += int(items[k]["len"] == n["len"] and items[k]["dot"] == n["dot"])
    for n in gt["bars"]:
        if n["st"] not in m: acc["bar_nost"] += 1; continue
        si = m[n["st"]]; sp = tcSp(st[si])
        k = find(si, n["x"] * s, lambda it: it.get("bar"), 0.8 * sp)
        if k is None:
            # Schlussstrich am Zeilenende muss nicht erkannt werden
            if n["x"] * s > st[si]["x1"] - 1.0 * sp: acc["bar_end_miss"] += 1
            else: acc["bar_fn"] += 1
            continue
        used.add(k); acc["bar_tp"] += 1
    mapped = set(m.values())
    for k, it in enumerate(items):
        if k in used or it["st"] not in mapped: continue
        if it.get("bar"): acc["bar_fp"] += 1
        elif it.get("rest"): acc["rest_fp"] += 1
        else: acc["head_fp"] += 1
    if m: acc["key_n"] += 1; acc["key_ok"] += int(r["k"] == gt["key"])
    tu = set()
    for t in gt["tsigs"]:
        if t["st"] not in m: continue
        if t["c"] == 0: continue
        acc["ts_n"] += 1
        si = m[t["st"]]; sp = tcSp(st[si])
        for k, d in enumerate(r["tsigs"]):
            if k not in tu and d["st"] == si and abs(d["x"] - t["x"] * s) < 1.2 * sp and d["sig"] == TSN[t["c"]]:
                tu.add(k); acc["ts_ok"] += 1; break
    acc["ts_fp"] += sum(1 for k, d in enumerate(r["tsigs"]) if k not in tu and d["st"] in mapped)
    acc["ms"] += r["ms"]; acc["imgs"] += 1


def summary(a):
    f = lambda x, y: 100.0 * x / max(1, y)
    return {
        "Zeilen": f(a["staves_ok"], a["staves_gt"]),
        "Kopf_Recall": f(a["head_tp"], a["head_tp"] + a["head_fn"]), "Kopf_ohneZeile": f(a["head_nost"], a["head_tp"] + a["head_fn"] + a["head_nost"]),
        "Kopf_Precision": f(a["head_tp"], a["head_tp"] + a["head_fp"]),
        "Länge": f(a["len_ok"], a["head_tp"]),
        "Vorz_Recall": f(a["acc_ok"], a["acc_n"]), "Vorz_falsch_je100Noten": f(a["acc_fp"], a["head_tp"]),
        "Pause_Recall": f(a["rest_tp"], a["rest_tp"] + a["rest_fn"]), "Pause_Precision": f(a["rest_tp"], a["rest_tp"] + a["rest_fp"]),
        "Pause_Länge": f(a["rlen_ok"], a["rest_tp"]),
        "Strich_Recall": f(a["bar_tp"], a["bar_tp"] + a["bar_fn"]), "Strich_Precision": f(a["bar_tp"], a["bar_tp"] + a["bar_fp"]),
        "Tonart": f(a["key_ok"], a["key_n"]), "Takt_Recall": f(a["ts_ok"], a["ts_n"]), "Takt_falsch": a["ts_fp"],
        "ms_je_Seite": a["ms"] / max(1, a["imgs"]),
    }


def evaluate(H, files, weights=None):
    from collections import Counter
    acc = Counter()
    for fj in files:
        gt = json.load(open(fj))
        jpg = open(fj[:-5] + ".jpg", "rb").read()
        w0 = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_GRAYSCALE).shape[1]
        r = H.run(jpg, weights=weights, full=True)
        if "err" in r: print("Fehler", fj, r); continue
        score(gt, r, r["W"] / w0, acc)
    return summary(acc), acc


if __name__ == "__main__":
    files = sorted(glob.glob(os.path.join(sys.argv[1], "*.json")))
    if len(sys.argv) > 3: files = files[:int(sys.argv[3])]
    w = json.load(open(sys.argv[2])) if len(sys.argv) > 2 and sys.argv[2] != "-" else None
    H = Harness()
    s, a = evaluate(H, files, w)
    print(json.dumps({k: round(v, 1) for k, v in s.items()}, ensure_ascii=False))
