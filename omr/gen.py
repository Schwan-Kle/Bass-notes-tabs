"""Synthetische Notenseiten (Bassschlüssel) mit Grundwahrheit.
Verovio setzt zufällige Takte; danach Verfremdung wie Handyfoto/Bildschirmfoto.
Aufruf: python3 gen.py OUTDIR START ANZAHL [--clean]
Ergebnis je Seite: NNNNN.jpg + NNNNN.json (Pixelkoordinaten nach Verfremdung).
"""
import sys, os, re, json, random, math
import numpy as np, cv2, verovio, cairosvg

FONTS = ["Leipzig", "Bravura", "Gootville", "Leland", "Petaluma"]
PN = "cdefgab"
# Taktarten: Klasse für Netz 3 (0 = keine der sechs)
TSIGS = [("2/4", 1, None), ("3/4", 2, None), ("4/4", 3, None), ("4/4", 3, "common"), ("6/8", 4, None),
         ("5/4", 5, None), ("2/2", 6, None), ("2/2", 6, "cut"), ("3/8", 0, None), ("12/8", 0, None), ("7/8", 0, None), ("9/8", 0, None)]
TSW = [8, 12, 14, 6, 9, 4, 4, 3, 2, 2, 1, 1]
DUR = {16: "1", 8: "2", 4: "4", 2: "8", 1: "16"}


def pfromdia(d):  # d = diatonischer Index (oct*7+step); G2 = 2*7+4 = 18 -> p 0
    return d - 18


def rand_piece(rng):
    ts, tcls, sym = rng.choices(TSIGS, TSW)[0]
    ts0, tcls0, sym0 = ts, tcls, sym
    num, den = map(int, ts.split("/"))
    steps = num * 16 // den
    ks = rng.choice([0, 0, 1, -1, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5, 6, -6, 7, -7])
    nmeas = rng.randint(6, 16)
    meta = {}
    uid = [0]

    def nid(k):
        uid[0] += 1
        return "%s%d" % (k, uid[0])
    compound = den == 8 and num % 3 == 0
    beat = 6 if compound else (8 if (ts == "2/2") else 4)
    style = rng.random()  # 0..1 rhythmische Dichte
    lo, hi = rng.choice([(-9, 9), (-6, 8), (-4, 10), (-9, 14), (-2, 6)])
    cur = rng.randint(lo, hi)
    measures = []
    tsch_at = {}
    for m in range(nmeas):
        els = []  # (type, xml)
        t = 0
        if m > 0 and rng.random() < 0.04:  # Taktwechsel
            ts2, tcls2, sym2 = rng.choices(TSIGS, TSW)[0]
            num2, den2 = map(int, ts2.split("/"))
            tsch_at[m] = (ts2, tcls2, sym2)
            num, den, steps, tcls, sym = num2, den2, num2 * 16 // den2, tcls2, sym2
            compound = den == 8 and num % 3 == 0
            beat = 6 if compound else (8 if ts2 == "2/2" else 4)
        if rng.random() < 0.05:  # ganztaktige Pause
            i = nid("mr")
            meta[i] = {"k": "rest", "len": 16, "dot": 0, "full": 1}
            measures.append(('<mRest xml:id="%s"/>' % i, steps))
            continue
        groups = []  # Liste von Elementen je Schlag
        evs = []
        while t < steps:
            room = steps - t
            opts = [l for l in (16, 12, 8, 6, 4, 3, 2, 1) if l <= room]
            w = []
            for l in opts:
                base = {16: 1, 12: 1, 8: 3, 6: 2, 4: 6, 3: 2, 2: 6, 1: 4}[l]
                if style > 0.6 and l <= 2: base *= 2
                if style < 0.3 and l >= 4: base *= 2
                # nicht über Schlaggrenzen auf ungerade Positionen
                if l in (3, 6, 12) and t % 2: base = 0
                if l >= 4 and t % 4 and not compound: base *= 0.2
                w.append(base)
            if sum(w) == 0: w = [1] * len(opts)
            l = rng.choices(opts, w)[0]
            dot = 1 if l in (3, 6, 12) else 0
            base = l * 2 // 3 if dot else l
            if rng.random() < (0.12 if style < 0.5 else 0.2):
                i = nid("r")
                meta[i] = {"k": "rest", "len": base, "dot": dot}
                evs.append((t, l, '<rest xml:id="%s" dur="%s"%s/>' % (i, DUR[base], ' dots="1"' if dot else ''), base))
            else:
                step = rng.choice([-2, -1, -1, 1, 1, 2, 0, 3, -3, 4, -4, 7, -7]) if rng.random() < 0.9 else rng.randint(-5, 5)
                cur = max(lo, min(hi, cur + step))
                notes = [cur]
                if rng.random() < 0.06:
                    notes.append(min(hi + 4, cur + rng.choice([2, 4, 7])))
                xs = []
                for p in notes:
                    d = p + 18
                    oc, s = divmod(d, 7)
                    i = nid("n")
                    acc = None
                    if rng.random() < 0.12:
                        acc = rng.choice(["s", "f", "n", "s", "f"])
                    meta[i] = {"k": "note", "p": p, "len": base, "dot": dot, "acc": acc}
                    xs.append('<note xml:id="%s" pname="%s" oct="%d"%s%s/>' % (i, PN[s], oc, ' accid="%s"' % acc if acc else '',
                                                                                  '' if len(notes) > 1 else ' dur="%s"%s' % (DUR[base], ' dots="1"' if dot else '')))
                if len(notes) > 1:
                    x = '<chord dur="%s"%s>%s</chord>' % (DUR[base], ' dots="1"' if dot else '', "".join(xs))
                else:
                    x = xs[0]
                evs.append((t, l, x, base))
            t += l
        # Balken je Schlag
        out = []
        i = 0
        while i < len(evs):
            t0, l0, x0, b0 = evs[i]
            if b0 <= 2 and '<rest' not in x0:
                bt = t0 // beat
                j = i
                grp = []
                while j < len(evs) and evs[j][3] <= 2 and evs[j][0] // beat == bt and '<rest' not in evs[j][2]:
                    grp.append(evs[j][2]); j += 1
                if len(grp) >= 2:
                    out.append("<beam>%s</beam>" % "".join(grp)); i = j; continue
            out.append(x0); i += 1
        measures.append(("".join(out), steps))
    return ts0, tcls0, sym0, ks, measures, meta, tsch_at


def build_mei(rng, piece):
    ts, tcls, sym, ks, measures, meta, tsch_at = piece
    num, den = ts.split("/")
    kss = "0" if ks == 0 else "%d%s" % (abs(ks), "s" if ks > 0 else "f")
    symattr = ' meter.sym="%s"' % sym if sym else ''
    body = []
    for m, (xml, steps) in enumerate(measures):
        pre = ""
        if m in tsch_at:
            t2, c2, s2 = tsch_at[m]
            n2, d2 = t2.split("/")
            pre = '<scoreDef meter.count="%s" meter.unit="%s"%s/>' % (n2, d2, ' meter.sym="%s"' % s2 if s2 else '')
        extra = ""
        if rng.random() < 0.15:
            extra += '<dynam staff="1" tstamp="1">%s</dynam>' % rng.choice(["p", "mf", "f", "pp", "ff", "mp"])
        if rng.random() < 0.12:
            extra += '<harm staff="1" tstamp="1">%s</harm>' % rng.choice(["Am", "C7", "G", "Dm7", "E", "F#m", "Bb"])
        body.append('%s<measure n="%d"><staff n="1"><layer n="1">%s</layer></staff>%s</measure>' % (pre, m + 1, xml, extra))
    tempo = ''
    title = ''
    mei = ('<?xml version="1.0" encoding="UTF-8"?><mei xmlns="http://www.music-encoding.org/ns/mei" meiversion="5.0"><meiHead><fileDesc><titleStmt><title>x</title></titleStmt><pubStmt/></fileDesc></meiHead><music><body><mdiv><score>'
           '<scoreDef><staffGrp><staffDef n="1" lines="5" clef.shape="F" clef.line="4" keysig="%s" meter.count="%s" meter.unit="%s"%s/></staffGrp></scoreDef>'
           '<section>%s</section></score></mdiv></body></music></mei>') % (kss, num, den, symattr, "".join(body))
    return mei


def num(s):
    return float(s)


def parse_svg(svg, meta, piece):
    """Grundwahrheit aus Verovio-SVG (Einheiten der viewBox)."""
    out = {"staves": [], "notes": [], "rests": [], "bars": [], "accs": [], "keys": [], "tsigs": []}
    vb = re.search(r'viewBox="0 0 (\d+) (\d+)"', svg)
    W, H = int(vb.group(1)), int(vb.group(2))
    tr = re.search(r'class="page-margin" transform="translate\((-?\d+), (-?\d+)\)"', svg)
    ox, oy = int(tr.group(1)), int(tr.group(2))
    # Systeme/Notenzeilen: Linien-Pfade in Reihenfolge
    for m in re.finditer(r'<g id="[^"]*" class="staff">\s*<g id="bbox-[^"]*" class="staff bounding-box">\s*<rect[^>]*/>\s*</g>((?:\s*<path d="M[-\d]+ \d+ L[-\d]+ \d+" stroke-width="\d+" />){5})', svg):
        ys = [int(q[1]) for q in re.findall(r'M(-?\d+) (\d+) L', m.group(1))]
        xs = re.findall(r'M(-?\d+) \d+ L(-?\d+)', m.group(1))[0]
        out["staves"].append({"x0": int(xs[0]) + ox, "x1": int(xs[1]) + ox, "ys": [y + oy for y in ys]})
    rows = {}
    for st in out["staves"]:
        k = tuple(st["ys"])
        if k in rows:
            rows[k]["x0"] = min(rows[k]["x0"], st["x0"]); rows[k]["x1"] = max(rows[k]["x1"], st["x1"])
        else:
            rows[k] = dict(st)
    out["staves"] = sorted(rows.values(), key=lambda a: a["ys"][0])
    def bbox(i):
        r = re.search(r'id="bbox-%s"[^>]*>\s*<rect x="(-?\d+)" y="(-?\d+)" height="(\d+)" width="(\d+)"' % re.escape(i), svg)
        if not r: return None
        x, y, h, w = map(int, r.groups())
        return x + ox, y + oy, w, h
    def stave_of(y):
        best, bi = 1e9, -1
        for k, st in enumerate(out["staves"]):
            d = abs(y - (st["ys"][0] + st["ys"][4]) / 2)
            if d < best: best, bi = d, k
        return bi
    for i, md in meta.items():
        b = bbox(i)
        if not b: continue
        x, y, w, h = b
        cx, cy = x + w / 2, y + h / 2
        si = stave_of(cy)
        if md["k"] == "note":
            out["notes"].append({"st": si, "x": cx, "y": cy, "p": md["p"], "len": md["len"], "dot": md["dot"], "acc": md["acc"], "w": w})
        else:
            out["rests"].append({"st": si, "x": cx, "y": cy, "len": md["len"], "dot": md["dot"], "full": md.get("full", 0)})
    # Vorzeichen vor Noten: accid-Gruppen; Zuordnung über die Note (Elterngruppe)
    for m in re.finditer(r'<g id="([^"]+)" class="note">(.*?)</g>\s*(?=<g id="[^"]+" class="(?:note|rest|chord|beam|stem)|</g>)', svg, re.S):
        pass
    for m in re.finditer(r'<g id="([^"]+)" class="accid">\s*<g id="bbox-[^"]*" class="accid bounding-box">\s*<rect x="(-?\d+)" y="(-?\d+)" height="(\d+)" width="(\d+)"[^>]*/>\s*</g>\s*<use xlink:href="#(E26[012])[^"]*" transform="translate\((-?\d+), (-?\d+)\)', svg):
        _, x, y, h, w, g, ux, uy = m.groups()
        x, y, h, w, ux, uy = int(x) + ox, int(y) + oy, int(h), int(w), int(ux) + ox, int(uy) + oy
        out["accs"].append({"x": x + w / 2, "y": uy, "t": {"E262": 1, "E260": 2, "E261": 3}[g], "st": stave_of(uy), "w": w})
    wmap = {}
    for a in out["accs"]: wmap.setdefault(a["t"], []).append(a["w"])
    for m in re.finditer(r'<g id="[^"]+" class="keyAccid">\s*<use xlink:href="#(E26[012])[^"]*" transform="translate\((-?\d+), (-?\d+)\)', svg):
        g, ux, uy = m.groups()
        t = {"E262": 1, "E260": 2, "E261": 3}[g]
        ux, uy = int(ux) + ox, int(uy) + oy
        st = out["staves"][stave_of(uy)]
        sp = (st["ys"][4] - st["ys"][0]) / 4
        w = np.median(wmap[t]) if t in wmap else {1: 0.78, 2: 0.64, 3: 0.52}[t] * sp
        out["keys"].append({"x": ux + w / 2, "y": uy, "t": t, "st": stave_of(uy)})
    for m in re.finditer(r'<g id="[^"]+" class="meterSig">\s*<g id="bbox-[^"]*" class="meterSig bounding-box">\s*<rect x="(-?\d+)" y="(-?\d+)" height="(\d+)" width="(\d+)"', svg):
        x, y, h, w = map(int, m.groups())
        out["tsigs"].append({"x": x + ox + w / 2, "y": y + oy + h / 2, "st": stave_of(y + oy + h / 2)})
    for m in re.finditer(r'<g id="[^"]+" class="barLine">\s*<g id="bbox-[^"]*" class="barLine bounding-box">\s*<rect x="(-?\d+)" y="(-?\d+)" height="(\d+)" width="(\d+)"', svg):
        x, y, h, w = map(int, m.groups())
        out["bars"].append({"x": x + ox + w / 2, "y": y + oy + h / 2, "st": stave_of(y + oy + h / 2)})
    return out, W, H


def assign_tsig_classes(gt, piece, rng_unused=None):
    ts, tcls, sym, ks, measures, meta, tsch_at = piece
    # Reihenfolge der Taktangaben: Zeilenanfang (Verovio wiederholt nur am Stückanfang) + Wechsel
    seq = [tcls] + [tsch_at[m][1] for m in sorted(tsch_at)]
    gt["tsigs"].sort(key=lambda a: (a["st"], a["x"]))
    for k, a in enumerate(gt["tsigs"]):
        a["c"] = seq[k] if k < len(seq) else 0
    gt["key"] = ks


# ---------------- Verfremdung ----------------
def photo(img, pts, rng, clean=False):
    """img: Graustufen float 0..1 (1 = Papier). pts: Nx2 Array. Gibt (bgr uint8, pts)."""
    H, W = img.shape
    if clean:
        out = (img * 255).astype(np.uint8)
        if rng.random() < 0.5:
            out = cv2.GaussianBlur(out, (3, 3), 0.6)
        return cv2.cvtColor(out, cv2.COLOR_GRAY2BGR), pts
    # Strichstärke
    r = rng.random()
    ink = 1 - img
    if r < 0.15:
        ink = cv2.dilate(ink, np.ones((2, 2), np.float32))
    elif r < 0.25:
        ink = cv2.erode(ink, np.ones((2, 1), np.float32)) * 0.5 + ink * 0.5
    img = 1 - np.clip(ink, 0, 1)
    # Rand um die Seite (Tisch)
    pad = int(rng.uniform(0.0, 0.12) * W)
    bg = rng.uniform(0.05, 0.7)
    big = np.full((H + 2 * pad, W + 2 * pad), bg, np.float32)
    big[pad:pad + H, pad:pad + W] = img
    pts = pts + pad
    img = big
    H, W = img.shape
    # Perspektive
    m = rng.uniform(0, 0.06)
    src = np.float32([[0, 0], [W, 0], [W, H], [0, H]])
    dst = src + np.float32([[rng.uniform(-m, m) * W, rng.uniform(-m, m) * H] for _ in range(4)])
    ang = rng.uniform(-7, 7) if rng.random() < 0.7 else rng.uniform(-1, 1)
    c = np.float32([W / 2, H / 2])
    R = np.float32([[math.cos(math.radians(ang)), -math.sin(math.radians(ang))], [math.sin(math.radians(ang)), math.cos(math.radians(ang))]])
    dst = (dst - c) @ R.T + c
    dst -= dst.min(0)
    nw, nh = int(dst[:, 0].max()) + 1, int(dst[:, 1].max()) + 1
    M = cv2.getPerspectiveTransform(src, dst)
    img = cv2.warpPerspective(img, M, (nw, nh), flags=cv2.INTER_LINEAR, borderValue=bg)
    pts = cv2.perspectiveTransform(pts.reshape(-1, 1, 2).astype(np.float32), M).reshape(-1, 2)
    H, W = img.shape
    # Wölbung (Buchseite): senkrechte Verschiebung abhängig von x
    if rng.random() < 0.4:
        amp = rng.uniform(0.005, 0.025) * H
        ph = rng.uniform(0, math.pi)
        fr = rng.uniform(0.5, 1.5)
        xs = np.arange(W, dtype=np.float32)
        off = amp * np.sin(ph + fr * math.pi * xs / W) * (1 + 0.5 * np.sin(math.pi * np.arange(H, dtype=np.float32)[:, None] / H))
        mapx = np.tile(xs, (H, 1))
        mapy = np.arange(H, dtype=np.float32)[:, None] + off
        img = cv2.remap(img, mapx, mapy.astype(np.float32), cv2.INTER_LINEAR, borderValue=bg)
        # Punkt: dst_y so dass dst_y + off(dst_x, dst_y) = src_y (zwei Iterationen)
        for q in pts:
            x = int(min(W - 1, max(0, q[0])))
            yy = q[1]
            for _ in range(3):
                yi = int(min(H - 1, max(0, yy)))
                yy = q[1] - off[yi, x]
            q[1] = yy
    # Beleuchtung: Verlauf + Schatten + Papierfarbe
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    g = 1 + rng.uniform(-0.35, 0.1) * ((xx / W - rng.random()) ** 2 + (yy / H - rng.random()) ** 2)
    if rng.random() < 0.4:
        cx, cy, rr = rng.random() * W, rng.random() * H, rng.uniform(0.2, 0.6) * max(W, H)
        g *= 1 - rng.uniform(0.15, 0.45) * np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * rr * rr))
    if rng.random() < 0.2:  # harte Schattenkante (Hand, Handy)
        a = rng.uniform(0, math.pi)
        d = (xx - W / 2) * math.cos(a) + (yy - H / 2) * math.sin(a)
        g *= 1 - rng.uniform(0.15, 0.35) * (1 / (1 + np.exp(np.clip(-(d - rng.uniform(-0.3, 0.3) * W) / rng.uniform(2, 30), -50, 50))))
    lo = rng.uniform(0.0, 0.25)
    img = (lo + (1 - lo) * img) * g * rng.uniform(0.75, 1.0)
    col = np.stack([img * rng.uniform(0.85, 1.0), img * rng.uniform(0.88, 1.0), img * rng.uniform(0.9, 1.0)], -1)
    # Unschärfe
    k = rng.choice([0, 0, 1, 1, 2, 3])
    if k:
        s = rng.uniform(0.4, 1.0) * k
        col = cv2.GaussianBlur(col, (0, 0), s)
    if rng.random() < 0.15:
        L = rng.randint(3, 7)
        ker = np.zeros((L, L), np.float32)
        ker[L // 2, :] = 1 / L
        Mr = cv2.getRotationMatrix2D((L / 2 - 0.5, L / 2 - 0.5), rng.uniform(0, 180), 1)
        ker = cv2.warpAffine(ker, Mr, (L, L))
        ker /= max(ker.sum(), 1e-6)
        col = cv2.filter2D(col, -1, ker)
    col = col + np.random.default_rng(rng.randint(0, 1 << 30)).normal(0, rng.uniform(0, 0.04), col.shape)
    out = np.clip(col * 255, 0, 255).astype(np.uint8)
    if rng.random() < 0.08:  # Bildschirmfoto im Dunkelmodus
        out = 255 - out
    return out, pts


def render(rng, clean=False):
    piece = rand_piece(rng)
    mei = build_mei(rng, piece)
    tk = verovio.toolkit()
    font = rng.choice(FONTS) if not clean else rng.choice(["Leipzig", "Bravura", "Leland"])
    pw = rng.choice([1800, 2100, 2400, 2800])
    tk.setOptions({"svgBoundingBoxes": True, "pageWidth": pw, "pageHeight": 60000, "scale": 100, "adjustPageHeight": True,
                   "footer": "none", "header": "none", "font": font, "breaks": "auto",
                   "spacingLinear": rng.uniform(0.2, 0.35), "spacingNonLinear": rng.uniform(0.5, 0.7),
                   "staffLineWidth": rng.uniform(0.1, 0.25), "stemWidth": rng.uniform(0.15, 0.3),
                   "spacingStaff": rng.uniform(6, 14), "pageMarginLeft": 50, "pageMarginRight": 50, "pageMarginTop": 50, "pageMarginBottom": 50})
    tk.loadData(mei)
    svg = tk.renderToSVG(1)
    meta = piece[5]
    gt, VW, VH = parse_svg(svg, meta, piece)
    assign_tsig_classes(gt, piece)
    sp_units = np.median([(s["ys"][4] - s["ys"][0]) / 4 for s in gt["staves"]])
    sp_px = rng.uniform(10, 24) if clean else rng.choice([rng.uniform(8, 14), rng.uniform(12, 26)])
    sc = sp_px / sp_units
    png = cairosvg.svg2png(bytestring=svg.encode(), output_width=int(VW * sc), output_height=int(VH * sc), background_color="white")
    img = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_GRAYSCALE).astype(np.float32) / 255
    # alle Punkte sammeln
    pts = []
    def add(x, y):
        pts.append([x * sc, y * sc]); return len(pts) - 1
    for s in gt["staves"]:
        s["pi"] = [[add(s["x0"] + (s["x1"] - s["x0"]) * f, y) for y in s["ys"]] for f in np.linspace(0, 1, 9)]
    for key in ("notes", "rests", "bars", "accs", "keys", "tsigs"):
        for a in gt[key]:
            a["pi"] = add(a["x"], a["y"])
    pts = np.float32(pts)
    out, pts = photo(img, pts, rng, clean)
    for s in gt["staves"]:
        s["pts"] = [[pts[i].tolist() for i in col] for col in s["pi"]]
        del s["pi"]
        s["sp"] = sp_px
    for key in ("notes", "rests", "bars", "accs", "keys", "tsigs"):
        for a in gt[key]:
            a["x"], a["y"] = map(float, pts[a.pop("pi")])
    gt["font"] = font
    gt["sp"] = sp_px
    return out, gt


if __name__ == "__main__":
    od, start, n = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    clean = "--clean" in sys.argv
    os.makedirs(od, exist_ok=True)
    for i in range(start, start + n):
        rng = random.Random(i * 7919 + (1 if clean else 0))
        try:
            img, gt = render(rng, clean)
        except Exception as e:
            print("Fehler", i, e); continue
        cv2.imwrite(os.path.join(od, "%05d.jpg" % i), img, [cv2.IMWRITE_JPEG_QUALITY, rng.randint(40, 92) if not clean else 95])
        json.dump(gt, open(os.path.join(od, "%05d.json" % i), "w"))
