"""Kleine Netze trainieren (PyTorch), 8-Bit quantisieren, als NNP/NNA/NNT exportieren.
python3 train.py NETZ(1|2|3) train1.npz[,train2.npz] val.npz out.json [--w 4,8,16 --f 32 --ep 12]
"""
import sys, json, re, base64, argparse, math, time
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F

torch.set_num_threads(2)
POSW = 1.0
LS = 0.05
CW = {2: 2.5, 3: 3.5}
NOUT = {1: 11, 2: 4, 3: 7}
NCLS = {1: 4, 2: 4, 3: 7}


class FQ(torch.autograd.Function):
    @staticmethod
    def forward(ctx, w):
        s = w.abs().max() / 127 + 1e-12
        return torch.round(w / s).clamp(-127, 127) * s
    @staticmethod
    def backward(ctx, g):
        return g


class Net(nn.Module):
    def __init__(self, w=(4, 8, 16), f=32, out=11):
        super().__init__()
        self.c = nn.ModuleList([nn.Conv2d(1, w[0], 3, padding=1), nn.Conv2d(w[0], w[1], 3, padding=1), nn.Conv2d(w[1], w[2], 3, padding=1)])
        self.f1 = nn.Linear(w[2] * 6 * 2, f)
        self.f2 = nn.Linear(f, out)
        self.q = False
        self.drop = nn.Dropout(0.1)

    def W(self, m):
        return FQ.apply(m.weight) if self.q else m.weight

    def forward(self, x):
        for c in self.c:
            x = F.relu(F.max_pool2d(F.conv2d(x, self.W(c), c.bias, padding=1), 2))
        x = x.flatten(1)
        x = F.relu(F.linear(x, self.W(self.f1), self.f1.bias))
        x = self.drop(x)
        return F.linear(x, self.W(self.f2), self.f2.bias)

    def layers(self):
        return list(self.c) + [self.f1, self.f2]


def export(net):
    q, s, b, sh = [], [], [], []
    for l in net.layers():
        w = l.weight.detach().numpy().astype(np.float64)
        sc = np.abs(w).max() / 127
        qi = np.clip(np.round(w / sc), -127, 127).astype(np.int8)
        q.append(qi.reshape(-1)); s.append(float("%.6g" % sc))
        b.append([float("%.5g" % v) for v in l.bias.detach().numpy()])
        if w.ndim == 4: sh.append([w.shape[0], w.shape[1], 9])
        else: sh.append([w.shape[0], w.shape[1], 1])
    raw = np.concatenate(q).tobytes()
    return {"sh": sh, "s": s, "b": b, "w": base64.b64encode(raw).decode()}


def load_js(P, net):
    raw = np.frombuffer(base64.b64decode(P["w"]), np.int8)
    o = 0
    for k, l in enumerate(net.layers()):
        n = l.weight.numel()
        l.weight.data = torch.tensor(raw[o:o + n].astype(np.float32) * P["s"][k]).reshape(l.weight.shape); o += n
        l.bias.data = torch.tensor(np.array(P["b"][k], np.float32))


def js_from_html(path, name):
    s = open(path).read()
    m = re.search(r"var %s=(\{.*?\});" % name, s)
    t = m.group(1)
    t = re.sub(r"(\w+):", r'"\1":', t)
    return json.loads(t)


def load(paths, k):
    X, Y = [], []
    for p in paths.split(","):
        d = np.load(p)
        X.append(d["X%d" % (k - 1)]); Y.append(d["Y%d" % (k - 1)])
    return np.concatenate(X), np.concatenate(Y)


def lossf(k, o, y, ls=None):
    ls = LS if ls is None else ls
    if k == 1:
        cls, li, dt, mk = y[:, 0].long(), y[:, 1].long(), y[:, 2].long(), y[:, 3].float()
        cw = care(y).float()
        if y.shape[1] >= 5:
            far = torch.zeros_like(cls, dtype=torch.bool)
            for kk, (a, b) in TOL.items(): far |= (cls == kk) & (y[:, 4] >= b)
            cls = torch.where(far, torch.zeros_like(cls), cls)
            mk = mk * (~far).float()
        l = (F.cross_entropy(o[:, :4], cls, label_smoothing=ls, reduction="none") * cw).sum() / cw.sum().clamp(min=1)
        l2 = (F.cross_entropy(o[:, 4:9], li, reduction="none") * mk).sum() / mk.sum().clamp(min=1)
        l3 = (F.cross_entropy(o[:, 9:11], dt, reduction="none") * mk).sum() / mk.sum().clamp(min=1)
        return l + 0.5 * l2 + 0.3 * l3
    return F.cross_entropy(o, y.long(), label_smoothing=ls)


# Abstand zum Ziel (in 1/100 Linienabständen): nah = positiv, Zwischenzone = egal
TOL = {1: (25, 40), 2: (30, 60), 3: (45, 70)}


def care(y):
    """1 = Beispiel zählt; 0 = Zwischenzone (weder sicher Treffer noch sicher daneben)."""
    if y.shape[1] < 5: return torch.ones(len(y), dtype=torch.bool) if torch.is_tensor(y) else np.ones(len(y), bool)
    c, d = y[:, 0], y[:, 4]
    keep = (c == 0) | (d < 0)
    for k, (a, b) in TOL.items():
        keep = keep | ((c == k) & (d < a)) | ((c == k) & (d >= b))
    return keep


def poslabel(y):
    """Klasse mit Zwischenzonen-Regel: weiter weg als b -> 'nichts'."""
    if y.shape[1] < 5: return y[:, 0]
    c = y[:, 0].copy(); d = y[:, 4]
    for k, (a, b) in TOL.items():
        c[(c == k) & (d >= b)] = 0
    return c


def metrics(k, net, X, Y, bs=4096):
    net.eval(); outs = []
    with torch.no_grad():
        for i in range(0, len(X), bs):
            outs.append(net(torch.tensor(X[i:i + bs], dtype=torch.float32).unsqueeze(1) / 255))
    o = torch.cat(outs).numpy()
    if k == 1:
        keep = care(Y); o = o[keep]; Y = Y[keep]
        p = o[:, :4].argmax(1); y = poslabel(Y)
        r = {}
        for c, nm in ((1, "Kopf"), (2, "Strich"), (3, "Pause")):
            tp = ((p == c) & (y == c)).sum(); r[nm + "_R"] = tp / max(1, (y == c).sum()); r[nm + "_P"] = tp / max(1, (p == c).sum())
        mk = Y[:, 3] == 1
        r["Länge"] = (o[mk, 4:9].argmax(1) == Y[mk, 1]).mean(); r["Punkt"] = (o[mk, 9:11].argmax(1) == Y[mk, 2]).mean()
        r["err"] = (p != y).mean()
        return r
    p = o.argmax(1)
    r = {"acc": (p == Y).mean(), "pos_R": ((p == Y) & (Y > 0)).sum() / max(1, (Y > 0).sum()), "neg_FP": ((p > 0) & (Y == 0)).sum() / max(1, (Y == 0).sum())}
    return r


def augment(x):
    # x: B,1,48,16 in 0..1 — Kontrast, Rauschen, leichte Unschärfe
    B = x.shape[0]
    g = torch.empty(B, 1, 1, 1).uniform_(0.7, 1.25)
    x = (x * g).clamp(0, 1)
    if torch.rand(1) < 0.5:
        x = x + torch.randn_like(x) * torch.empty(B, 1, 1, 1).uniform_(0, 0.05)
    m = torch.rand(B) < 0.2
    if m.any():
        k = torch.tensor([[1, 2, 1], [2, 4, 2], [1, 2, 1]], dtype=torch.float32).view(1, 1, 3, 3) / 16
        x[m] = F.conv2d(x[m], k, padding=1)
    return x.clamp(0, 1)


def train(k, Xtr, Ytr, Xva, Yva, w, f, ep, init=None, lr=3e-3, qep=3, log=print):
    net = Net(w, f, NOUT[k])
    if init is not None: load_js(init, net)
    opt = torch.optim.AdamW(net.parameters(), lr=lr, weight_decay=1e-4)
    Xt = torch.tensor(Xtr); Yt = torch.tensor(Ytr.astype(np.int64))
    n = len(Xt); bs = 512
    steps = ep * (n // bs)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=lr, total_steps=steps + qep * (n // bs) + 10, pct_start=0.15)
    # Klassen ausgleichen: positive Beispiele öfter ziehen
    lab = poslabel(Ytr) if k == 1 else Ytr
    wts = np.where(lab > 0, POSW, 1.0)
    if k == 1: wts = np.choose(lab.astype(np.int64), [1.0, 1.0, CW[2], CW[3]])
    wts = wts / wts.sum()
    best = None
    for e in range(ep + qep):
        net.train(); net.q = e >= ep
        t0 = time.time()
        idx = np.random.choice(n, n, p=wts)
        tl = 0
        for i in range(0, n - bs + 1, bs):
            b = idx[i:i + bs]
            x = augment(Xt[b].float().unsqueeze(1) / 255)
            o = net(x)
            loss = lossf(k, o, Yt[b])
            opt.zero_grad(); loss.backward(); opt.step(); sched.step(); tl += loss.item()
        net.q = e >= ep
        m = metrics(k, net, Xva, Yva)
        log("Netz%d Epoche %d%s Verlust %.4f %s (%.0fs)" % (k, e, " QAT" if net.q else "", tl / (n // bs), {a: round(float(v), 4) for a, v in m.items()}, time.time() - t0))
    net.q = True
    return net


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("k", type=int); ap.add_argument("tr"); ap.add_argument("va"); ap.add_argument("out")
    ap.add_argument("--w", default="4,8,16"); ap.add_argument("--f", type=int, default=32); ap.add_argument("--ep", type=int, default=12)
    ap.add_argument("--init", default=None); ap.add_argument("--lr", type=float, default=3e-3); ap.add_argument("--posw", type=float, default=1.0); ap.add_argument("--ls", type=float, default=0.05)
    a = ap.parse_args()
    POSW = a.posw; LS = a.ls
    k = a.k
    Xtr, Ytr = load(a.tr, k); Xva, Yva = load(a.va, k)
    print("Daten", Xtr.shape, Xva.shape, np.bincount((Ytr[:, 0] if k == 1 else Ytr).astype(np.int64)))
    init = None
    if a.init:
        init = json.load(open(a.init)) if a.init.endswith(".json") else js_from_html(a.init, {1: "NNP", 2: "NNA", 3: "NNT"}[k])
        net0 = Net(tuple(x[0] for x in init["sh"][:3]), init["sh"][3][0], NOUT[k]); load_js(init, net0)
        print("Alt:", {q: round(float(v), 4) for q, v in metrics(k, net0, Xva, Yva).items()})
    net = train(k, Xtr, Ytr, Xva, Yva, tuple(map(int, a.w.split(","))), a.f, a.ep, init=init, lr=a.lr)
    P = export(net)
    # Kontrolle: exportierte Gewichte neu laden
    n2 = Net(tuple(map(int, a.w.split(","))), a.f, NOUT[k]); load_js(P, n2)
    print("Export:", {q: round(float(v), 4) for q, v in metrics(k, n2, Xva, Yva).items()})
    json.dump(P, open(a.out, "w"))
