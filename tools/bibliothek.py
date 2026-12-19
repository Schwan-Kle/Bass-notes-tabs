#!/usr/bin/env python3
"""Erzeugt die Bibliothek der App: lib/*.musicxml und lib/index.json.

Alle Stücke sind eigene Notensetzungen für die App (CC0).
Volkslieder und frühe Klassik-Stücke: nur gemeinfreie Melodien, aus dem Gedächtnis neu gesetzt.
Cello-Auszüge: gemeinfreie Werke, Tonhöhen/Rhythmus aus dem music21-Korpus (tools/cello_auszuege.json).
Funk, Rock, Übungen: eigene Muster im Stil, keine Basslinien bekannter Songs.

Schreibweise je Takt: "Ton:Länge" mit Länge in Sechzehnteln, getrennt durch Leerzeichen.
Ton = klingende Tonhöhe (Bass: E1 = leere E-Saite; Gitarre: E2; Gesang/Klavier: C4 = eingestrichenes c),
z. B. C2, F#1, Bb1; r = Pause; mehrere Töne gleichzeitig mit + (z. B. E2+B2+E3:2).
Instrument je Stück: inst = bass (Standard), guitar, voice oder piano.
lage (nur Bass, Zahl oder Liste je Takt) = feste Lage; Lieder, Klassik und Stücke mit griffe=True: bass_griffe() berechnet bequeme Griffe; keys/secs = {Takt: Vorzeichen/Abschnittsname} ab 0.
Akkordsymbole je Takt: "Sym" oder "Sym@Position" (Position in Sechzehnteln), mehrere mit Komma.
Tuolen (ein Schlag): N{Ton,Ton:k,…} mit N = 3 (Achteltriole), 5 (Quintole) oder 6 (Sextole); k = Länge in Tuolen-Einheiten
(Standard 1, Summe = N), Ton auch r; z. B. 5{C2,D2,E2,F2,G2} oder 5{A1:2,r,C2:2}. Zählt als 4 Sechzehntel.
Aufruf:  python3 tools/bibliothek.py   (im Repo-Hauptordner)
"""
import json, os
from xml.sax.saxutils import escape

STEP = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11, "H": 11}
TYPES = {16: ("whole", 0), 12: ("half", 1), 8: ("half", 0), 6: ("quarter", 1), 4: ("quarter", 0),
         3: ("eighth", 1), 2: ("eighth", 0), 1: ("16th", 0)}
KINDS = [("maj7", "major-seventh"), ("5", "power"), ("m7", "minor-seventh"), ("7", "dominant"), ("m", "minor"), ("", "major")]


def split_len(d):
    """Zerlegt eine Länge in darstellbare Notenwerte (werden übergebunden)."""
    out = []
    for v in (16, 12, 8, 6, 4, 3, 2, 1):
        while d >= v:
            out.append(v)
            d -= v
    return out


DIV = {"q": 4}  # divisions je Viertel: 4, bei Stücken mit Tuolen 60
TUP = {3: ({1: ("eighth", 0), 2: ("quarter", 0)}, 2), 5: ({1: ("16th", 0), 2: ("eighth", 0), 3: ("eighth", 1), 4: ("quarter", 0)}, 4),
       6: ({1: ("16th", 0), 2: ("eighth", 0), 3: ("eighth", 1), 4: ("quarter", 0)}, 4)}


def tup_items(tok):
    """N{…} -> (N, [(Ton, k, Zeichen)]) oder None."""
    if "{" not in tok:
        return None
    n, body = tok.split("{", 1)
    out = []
    for it in body.rstrip("}").split(","):
        p, _, rest = it.partition(":")
        num = "".join(c for c in rest if c.isdigit())
        out.append((p, int(num or 1), rest[len(num):]))
    if sum(k for _, k, _ in out) != int(n):
        raise SystemExit("Tuole %s: Summe der Längen ist nicht %s" % (tok, n))
    return int(n), out


OCT = {"bass": 1, "guitar": 1, "voice": 0, "piano": 0}  # Bass und Gitarre werden eine Oktave höher notiert, als sie klingen
CUR = {"inst": "bass", "lage": None, "griffe": None}


GOPEN = [64, 59, 55, 50, 45, 40]  # Gitarre: Saite 1 = hohe e … 6 = tiefe E


BOPEN = [43, 38, 33, 28]  # Bass: Saite 1 = G … 4 = E


def midi_of(p):
    step, rest = p[0], p[1:]
    alter = 0
    while rest and rest[0] in "#b":
        alter += 1 if rest[0] == "#" else -1
        rest = rest[1:]
    return (int(rest) + 1) * 12 + STEP[step] + alter


def bass_pos(p, lage):
    """Saite/Bund in fester Lage: Bünde lage … lage+3 (ein Finger je Bund), sonst einen Bund tiefer oder höher."""
    m = midi_of(p)
    for lo, hi in ((lage, lage + 3), (lage - 1, lage + 4)):
        c = [(s + 1, m - BOPEN[s]) for s in range(4) if max(0, lo) <= m - BOPEN[s] <= hi]
        if c:
            return c[0]
    raise SystemExit("Ton %s nicht in Lage %d" % (p, lage))


def bass_griffe(evs):
    """Bequeme Griffe für eine ganze Bassstimme: tiefe Lage, wenig Lagenwechsel, gebundene Töne auf einer Saite.
    evs = [(Ton, Länge davor seit letztem Anschlag, gebunden)]; Ergebnis je Ton (Saite, Bund). Kürzester Weg über (Saite, Bund, Lage)."""
    best = None
    for p, dt, leg in evs:
        m, cur = midi_of(p), {}
        for s in range(4):
            f = m - BOPEN[s]
            if not 0 <= f <= 15:
                continue
            for pos in range(1, 13):
                if f and not pos <= f <= pos + 3:
                    continue
                own = 0.12 * (pos - 1) + (0.0 if f or pos <= 3 else 0.8)
                if best is None:
                    cur[(s, f, pos)] = (own, [(s + 1, f)])
                    continue
                opt = None
                for (s0, f0, p0), (c, way) in best.items():
                    k = c + own + 0.05 * abs(s - s0)
                    if pos != p0:
                        k += (1.0 + 0.4 * abs(pos - p0)) * (0.6 if dt >= 8 or f0 == 0 else 1)
                    if m - BOPEN[s] == f0 + BOPEN[s0] - BOPEN[s] and s != s0:
                        k += 1
                    if leg and s != s0:
                        k += 3
                    if opt is None or k < opt[0]:
                        opt = (k, way)
                cur[(s, f, pos)] = (opt[0], opt[1] + [(s + 1, f)])
        best = cur
    return min(best.values(), key=lambda x: x[0])[1] if best else []


def stimme(bars):
    """Alle Töne eines Stücks für bass_griffe()."""
    out, dt = [], 0
    for tok in " ".join(bars).split():
        tu = tup_items(tok)
        if tu:
            for p, k, mk in tu[1]:
                if p != "r":
                    out.append((p, dt, "h" in mk))
                    dt = 0
                dt += k * 4 / tu[0]
            continue
        p, rest = tok.split(":")
        d = int("".join(c for c in rest if c.isdigit()))
        if p != "r":
            out.append((p, dt, "h" in rest))
            dt = 0
        dt += d
    return out


def guitar_pos(ms):
    """Saite/Bund für einen Ton oder Akkord: tiefster Ton auf E- oder A-Saite (Bund ≤ 7), die übrigen auf den nächsthöheren Saiten;
    Einzeltöne in der tiefsten Lage (kleinster Bund)."""
    ms = sorted(ms)
    if len(ms) == 1:
        c = [(m - GOPEN[s], s) for s in range(6) for m in ms if 0 <= m - GOPEN[s] <= 12]
        f, s = min(c, key=lambda x: (x[0], x[1]))
        return [(s + 1, f)]
    for s0 in (5, 4, 3):
        f0 = ms[0] - GOPEN[s0]
        if 0 <= f0 <= 7:
            out = []
            for k, m in enumerate(ms):
                s = s0 - k
                if s < 0 or not 0 <= m - GOPEN[s] <= 12:
                    break
                out.append((s + 1, m - GOPEN[s]))
            else:
                return out
    return [None] * len(ms)


def note_xml(p, d, tie_in, tie_out, mark, slur_start, tab=None, tup=None):
    if "+" in p or (CUR["inst"] == "guitar" and p != "r" and tab is None):
        ps = p.split("+")
        pos = guitar_pos([midi_of(q) for q in ps]) if CUR["inst"] == "guitar" else [None] * len(ps)
        order = sorted(range(len(ps)), key=lambda k: midi_of(ps[k]))
        tabs = {order[i]: pos[i] for i in range(len(ps))}
        return "".join(note_xml(q, d, tie_in, tie_out, mark if k == 0 else mark.replace("h", ""), slur_start and k == 0, tabs[k] or False, tup)
                       .replace("<note>", "<note><chord/>" if k else "<note>", 1) for k, q in enumerate(ps))
    """p = Ton oder r; mark: x = Dead Note, a = Akzent, s = staccato, h = gebunden (Hammer-on/Legato) vom Vorton."""
    if CUR["inst"] == "bass" and CUR["lage"] is not None and p != "r":
        tab = bass_pos(p, CUR["lage"])
    elif tab is None and CUR["griffe"] and p != "r":
        tab = CUR["griffe"][0]
    if tup:  # (N, k, start, stop)
        n, k, t0, t1 = tup
        typ, dot = TUP[n][0][k]
        dur = DIV["q"] * k // n
    else:
        typ, dot = TYPES[d]
        dur = d * DIV["q"] // 4
    x = "<note>"
    if p == "r":
        x += "<rest/>"
    else:
        step, rest = p[0], p[1:]
        alter = 0
        while rest and rest[0] in "#b":
            alter += 1 if rest[0] == "#" else -1
            rest = rest[1:]
        octave = int(rest) + OCT[CUR["inst"]]
        x += "<pitch><step>%s</step>%s<octave>%d</octave></pitch>" % (
            step, "<alter>%d</alter>" % alter if alter else "", octave)
    x += "<duration>%d</duration>" % dur
    if tie_in:
        x += '<tie type="stop"/>'
    if tie_out:
        x += '<tie type="start"/>'
    x += "<voice>1</voice><type>%s</type>%s" % (typ, "<dot/>" if dot else "")
    if tup:
        x += "<time-modification><actual-notes>%d</actual-notes><normal-notes>%d</normal-notes></time-modification>" % (tup[0], TUP[tup[0]][1])
    if "x" in mark:
        x += "<notehead>x</notehead>"
    nots = ""
    if tab:
        nots += "<technical><string>%d</string><fret>%d</fret></technical>" % tab
    if tup and tup[2]:
        nots += '<tuplet type="start" bracket="yes"/>'
    if tup and tup[3]:
        nots += '<tuplet type="stop"/>'
    if tie_in:
        nots += '<tied type="stop"/>'
    if tie_out:
        nots += '<tied type="start"/>'
    if "h" in mark:
        nots += '<slur type="stop"/>'
    if slur_start:
        nots += '<slur type="start"/>'
    art = ("<accent/>" if "a" in mark else "") + ("<staccato/>" if "s" in mark else "")
    if art:
        nots += "<articulations>%s</articulations>" % art
    if nots:
        x += "<notations>%s</notations>" % nots
    return x + "</note>"


def bar_xml(bar, tie_in=False):
    """Takt in Kurzschrift -> (MusicXML der Noten, Länge in Sechzehnteln).
    Kurzschrift: Ton:Länge[Zeichen]; Zeichen ~ = Haltebogen zum nächsten Ton, x = Dead Note,
    a = Akzent, s = staccato, h = gebunden vom vorigen Ton (Hammer-on/Legato)."""
    evs = []
    for tok in bar.split():
        if "{" in tok:
            evs.append([tok, 4, "{"])
            continue
        p, rest = tok.split(":")
        num = "".join(c for c in rest if c.isdigit())
        mark = rest[len(num):]
        evs.append([p, int(num), mark])
    out, tot = [], 0
    for i, (p, d, mark) in enumerate(evs):
        if mark == "{":
            n, items = tup_items(p)
            for j, (q, k, mk) in enumerate(items):
                out.append(note_xml(q, k, False, False, mk, False, None, (n, k, j == 0, j == len(items) - 1)))
                if CUR["griffe"] and q != "r":
                    CUR["griffe"].pop(0)
            tie_in = False
            tot += 4
            continue
        nxt = evs[i + 1] if i + 1 < len(evs) else None
        slur_start = bool(nxt and "h" in nxt[2])
        parts = split_len(d)
        for j, v in enumerate(parts):
            last = j == len(parts) - 1
            t_out = p != "r" and (not last or "~" in mark)
            t_in = p != "r" and (j > 0 or tie_in)
            out.append(note_xml(p, v, t_in, t_out, mark if j == 0 else mark.replace("h", "").replace("a", ""),
                                slur_start and last))
        if CUR["griffe"] and p != "r":
            CUR["griffe"].pop(0)
        tie_in = "~" in mark and p != "r"
        tot += d
    return "".join(out), tot, tie_in


def harmony_xml(sym, pos):
    root = sym[0]
    rest = sym[1:]
    alter = 0
    if rest[:1] in ("#", "b"):
        alter = 1 if rest[0] == "#" else -1
        rest = rest[1:]
    kind = "major"
    for suf, k in KINDS:
        if rest == suf:
            kind = k
            break
    off = "<offset>%d</offset>" % (pos * DIV["q"] // 4) if pos else ""
    return "<harmony><root><root-step>%s</root-step>%s</root><kind>%s</kind>%s</harmony>" % (
        root, "<root-alter>%d</root-alter>" % alter if alter else "", kind, off)


INSTX = {"bass": ("Bass", 34, "<clef><sign>F</sign><line>4</line></clef>"),
         "guitar": ("Guitar", 25, "<clef><sign>G</sign><line>2</line><clef-octave-change>-1</clef-octave-change></clef>"),
         "voice": ("Voice", 54, "<clef><sign>G</sign><line>2</line></clef>"),
         "piano": ("Piano", 1, "<clef><sign>G</sign><line>2</line></clef>")}


def score(p):
    inst = p.get("inst", "bass")
    CUR["inst"] = inst
    beats, btype = map(int, p["sig"].split("/"))
    steps = beats * 16 // btype
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<score-partwise version="3.1">',
           "<work><work-title>%s</work-title></work>" % escape(p["title"]),
           '<identification><creator type="composer">%s</creator><rights>%s</rights></identification>' % (
               escape(p["composer"]), escape(p["license"])),
           '<part-list><score-part id="P1"><part-name>%s</part-name>'
           '<midi-instrument id="P1-I1"><midi-program>%d</midi-program></midi-instrument></score-part></part-list>' % INSTX[inst][:2],
           '<part id="P1">']
    chords = p.get("chords", [])
    tie = False
    CUR["griffe"] = bass_griffe(stimme(p["bars"])) if inst == "bass" and p.get("lage") is None and (p["cat"] in ("Lieder", "Klassik") or p.get("griffe")) else None
    DIV["q"] = 60 if any("{" in b for b in p["bars"]) else 4
    for i, bar in enumerate(p["bars"]):
        m = '<measure number="%d">' % (i + 1)
        if i == 0:
            m += ("<attributes><divisions>%d</divisions><key><fifths>%d</fifths></key>"
                  "<time><beats>%d</beats><beat-type>%d</beat-type></time>"
                  "%s</attributes>") % (DIV["q"], p["key"], beats, btype, INSTX[inst][2])
            m += '<direction placement="above"><direction-type><metronome><beat-unit>quarter</beat-unit>' \
                 '<per-minute>%d</per-minute></metronome></direction-type><sound tempo="%d"/></direction>' % (p["bpm"], p["bpm"])
        ks = p.get("keys", {})
        if i and i in ks:
            m += "<attributes><key><fifths>%d</fifths></key></attributes>" % ks[i]
        if i in p.get("secs", {}):
            m += '<direction placement="above"><direction-type><rehearsal>%s</rehearsal></direction-type></direction>' % escape(p["secs"][i])
        lage = p.get("lage")
        CUR["lage"] = lage[i] if isinstance(lage, list) else lage
        if i < len(chords) and chords[i]:
            for c in chords[i].split(","):
                sym, _, pos = c.strip().partition("@")
                m += harmony_xml(sym, int(pos or 0))
        x, tot, tie = bar_xml(bar, tie)
        m += x
        if tot != steps:
            raise SystemExit("%s: Takt %d hat %d statt %d Sechzehntel" % (p["id"], i + 1, tot, steps))
        if i == len(p["bars"]) - 1:
            m += '<barline location="right"><bar-style>light-heavy</bar-style></barline>'
        out.append(m + "</measure>")
    out.append("</part></score-partwise>")
    return "\n".join(out)


PD = "Melodie gemeinfrei; Notensatz für diese App: CC0 (frei nutzbar)"
OWN = "Eigene Übung für diese App: CC0 (frei nutzbar)"


def rep(seq, n):
    return seq * n


def blues(pattern, chords_per_bar):
    return [pattern[c] for c in chords_per_bar]


BL = ["E", "E", "E", "E", "A", "A", "E", "E", "B", "A", "E", "B"]

PIECES = [
    # ---------- Kinderlieder und Traditionals ----------
    dict(id="alle-meine-entchen", title="Alle meine Entchen", composer="Volkslied", cat="Lieder", level=1,
         source="traditionelles Kinderlied", license=PD, sig="4/4", key=0, bpm=90,
         bars=["C2:4 D2:4 E2:4 F2:4", "G2:8 G2:8", "A2:4 A2:4 A2:4 A2:4", "G2:16", "A2:4 A2:4 A2:4 A2:4", "G2:16",
               "F2:4 F2:4 F2:4 F2:4", "E2:8 E2:8", "D2:4 D2:4 D2:4 D2:4", "C2:16"],
         chords=["C", "C", "F", "C", "F", "C", "F", "C", "G", "C"]),
    dict(id="haenschen-klein", title="Hänschen klein", composer="Volkslied", cat="Lieder", level=1,
         source="traditionelles Kinderlied (Melodie)", license=PD, sig="4/4", key=0, bpm=96,
         bars=["G2:4 E2:4 E2:8", "F2:4 D2:4 D2:8", "C2:4 D2:4 E2:4 F2:4", "G2:4 G2:4 G2:8",
               "G2:4 E2:4 E2:8", "F2:4 D2:4 D2:8", "C2:4 E2:4 G2:4 G2:4", "C2:16",
               "D2:4 D2:4 D2:4 D2:4", "D2:4 E2:4 F2:8", "E2:4 E2:4 E2:4 E2:4", "E2:4 F2:4 G2:8",
               "G2:4 E2:4 E2:8", "F2:4 D2:4 D2:8", "C2:4 E2:4 G2:4 G2:4", "C2:16"],
         chords=["C", "G", "C", "C", "C", "G", "C,G@8", "C", "G", "G", "C", "C", "C", "G", "C,G@8", "C"]),
    dict(id="bruder-jakob", title="Bruder Jakob", composer="Volkslied (Frère Jacques)", cat="Lieder", level=2,
         source="traditionelles Lied, auch als Kanon", license=PD, sig="4/4", key=0, bpm=100,
         bars=["C2:4 D2:4 E2:4 C2:4", "C2:4 D2:4 E2:4 C2:4", "E2:4 F2:4 G2:8", "E2:4 F2:4 G2:8",
               "G2:2 A2:2 G2:2 F2:2 E2:4 C2:4", "G2:2 A2:2 G2:2 F2:2 E2:4 C2:4", "C2:4 G1:4 C2:8", "C2:4 G1:4 C2:8"],
         chords=["C", "C", "C", "C", "C", "C", "C", "C"]),
    dict(id="amazing-grace", title="Amazing Grace", composer="Volksweise „New Britain“ (19. Jh.)", cat="Lieder", level=2,
         source="traditionelle Melodie, Erstdruck 1829", license=PD, sig="3/4", key=1, bpm=80,
         bars=["r:4 r:4 D2:4", "G2:8 B2:2 G2:2", "B2:8 A2:4", "G2:8 E2:4", "D2:8 D2:4", "G2:8 B2:2 G2:2", "B2:8 A2:4",
               "D3:12", "D3:8 B2:4", "D3:6 B2:2 G2:4", "D2:8 E2:4", "G2:8 E2:4", "D2:8 D2:4", "G2:8 B2:2 G2:2",
               "B2:8 A2:4", "G2:12"],
         chords=["", "G", "G", "C", "G", "G", "G", "D", "D", "G", "G", "C", "G", "G", "D", "G"]),
    # ---------- Klassik ----------
    dict(id="ode-an-die-freude", title="Ode an die Freude", composer="Ludwig van Beethoven (1770–1827)", cat="Klassik", level=1,
         source="Thema aus der 9. Sinfonie, 4. Satz", license=PD, sig="4/4", key=2, bpm=100,
         bars=["F#2:4 F#2:4 G2:4 A2:4", "A2:4 G2:4 F#2:4 E2:4", "D2:4 D2:4 E2:4 F#2:4", "F#2:6 E2:2 E2:8",
               "F#2:4 F#2:4 G2:4 A2:4", "A2:4 G2:4 F#2:4 E2:4", "D2:4 D2:4 E2:4 F#2:4", "E2:6 D2:2 D2:8"],
         chords=["D", "A", "D", "A", "D", "A", "D", "A,D@8"]),
    dict(id="kanon-pachelbel-bass", title="Kanon in D – Basslinie", composer="Johann Pachelbel (1653–1706)", cat="Klassik", level=1,
         source="Bassmodell des Kanons; zweiter Ton D eine Oktave höher (4-Saiter)", license=PD, sig="4/4", key=2, bpm=60,
         bars=rep(["D2:4 A1:4 B1:4 F#1:4", "G1:4 D2:4 G1:4 A1:4"], 4),
         chords=rep(["D,A@4,Bm@8,F#m@12", "G,D@4,G@8,A@12"], 4)),
    dict(id="cello-suite-1-praeludium", title="Cello-Suite Nr. 1 – Präludium (Anfang)", composer="Johann Sebastian Bach (1685–1750)", cat="Klassik", level=3,
         source="BWV 1007, Takte 1–4, eine Oktave tiefer für Bass", license=PD, sig="4/4", key=1, bpm=60,
         bars=[" ".join(x + ":1" for x in ["G1", "D2", "B2", "A2", "B2", "D2", "B2", "D2"] * 2),
               " ".join(x + ":1" for x in ["G1", "E2", "C3", "B2", "C3", "E2", "C3", "E2"] * 2),
               " ".join(x + ":1" for x in ["G1", "F#2", "C3", "B2", "C3", "F#2", "C3", "F#2"] * 2),
               " ".join(x + ":1" for x in ["G1", "G2", "B2", "A2", "B2", "G2", "B2", "F#2"] * 2)],
         chords=["G", "C", "D7", "G"]),
    # ---------- Übungen ----------
    dict(id="blues-grundton", title="12-Takt-Blues in E – Grundton", composer="Übung", cat="Übungen", level=1,
         source="eigene Übung", license=OWN, sig="4/4", key=4, bpm=90,
         bars=blues({"E": "E1:4 E1:4 E1:4 E1:4", "A": "A1:4 A1:4 A1:4 A1:4", "B": "B1:4 B1:4 B1:4 B1:4"}, BL),
         chords=[c + "7" for c in BL]),
    dict(id="blues-boogie", title="12-Takt-Blues in E – Boogie", composer="Übung", cat="Übungen", level=2,
         source="eigene Übung", license=OWN, sig="4/4", key=4, bpm=100,
         bars=blues({"E": "E1:2 G#1:2 B1:2 C#2:2 D2:2 C#2:2 B1:2 G#1:2",
                     "A": "A1:2 C#2:2 E2:2 F#2:2 G2:2 F#2:2 E2:2 C#2:2",
                     "B": "B1:2 D#2:2 F#2:2 G#2:2 A2:2 G#2:2 F#2:2 D#2:2"}, BL),
         chords=[c + "7" for c in BL]),
    dict(id="blues-walking", title="12-Takt-Blues in E – Walking Bass", composer="Übung", cat="Übungen", level=3,
         source="eigene Übung: Grundton, Terz, Quinte, Annäherung an den nächsten Grundton", license=OWN, sig="4/4", key=4, bpm=110,
         bars=["E1:4 G#1:4 B1:4 C#2:4", "E2:4 D2:4 B1:4 G#1:4", "E1:4 G#1:4 B1:4 C#2:4", "E2:4 D2:4 B1:4 G#1:4",
               "A1:4 C#2:4 E2:4 F#2:4", "A2:4 G2:4 E2:4 F1:4", "E1:4 G#1:4 B1:4 C#2:4", "E2:4 D2:4 B1:4 A#1:4",
               "B1:4 D#2:4 F#2:4 A#1:4", "A1:4 C#2:4 E2:4 F1:4", "E1:4 G#1:4 B1:4 C#2:4", "B1:4 D#2:4 F#2:4 F1:4"],
         chords=[c + "7" for c in BL]),
    dict(id="rock-achtel", griffe=True, title="Rock-Achtel", composer="Übung", cat="Rock", level=1,
         source="eigene Übung", license=OWN, sig="4/4", key=1, bpm=110,
         bars=rep(["E1:2 " * 8, "C2:2 " * 8, "D2:2 " * 8, "E1:2 E1:2 E1:2 E1:2 D2:2 D2:2 B1:2 B1:2"], 2),
         chords=rep(["Em", "C", "D", "Em,D@8"], 2)),
    dict(id="reggae", title="Reggae-Muster", composer="Übung", cat="Übungen", level=2,
         source="eigene Übung: Schlag 1 frei lassen", license=OWN, sig="4/4", key=0, bpm=76,
         bars=rep(["r:4 A1:4 C2:2 E2:2 A1:4", "r:4 D2:4 F#2:2 A2:2 D2:4"], 4),
         chords=rep(["Am", "D"], 4)),
    dict(id="funk-oktaven", title="Funk-Oktaven", composer="Übung", cat="Funk", level=3,
         source="eigene Übung: Sechzehntel, Grundton und Oktave", license=OWN, sig="4/4", key=4, bpm=90,
         bars=rep(["E1:1 r:1 E2:1 r:1 E1:1 E1:1 E2:1 r:1 E1:1 r:1 E2:1 r:1 E1:1 E1:1 E2:1 E2:1"], 2)
              + rep(["A1:1 r:1 A2:1 r:1 A1:1 A1:1 A2:1 r:1 A1:1 r:1 A2:1 r:1 A1:1 A1:1 A2:1 A2:1"], 2),
         chords=["E7", "E7", "A7", "A7"]),
    dict(id="country", title="Country – Grundton und Quinte", composer="Übung", cat="Übungen", level=1,
         source="eigene Übung", license=OWN, sig="4/4", key=0, bpm=100,
         bars=["C2:4 G1:4 C2:4 G1:4", "C2:4 G1:4 C2:4 G1:4", "F1:4 C2:4 F1:4 C2:4", "C2:4 G1:4 C2:4 G1:4",
               "G1:4 D2:4 G1:4 D2:4", "G1:4 D2:4 G1:4 D2:4", "C2:4 G1:4 C2:4 G1:4", "C2:16"],
         chords=["C", "C", "F", "C", "G", "G", "C", "C"]),
    dict(id="tonleitern", title="Tonleitern: C-Dur, G-Dur, e-Moll", composer="Übung", cat="Tonleitern", level=1,
         source="eigene Übung: je eine Oktave auf und ab", license=OWN, sig="4/4", key=0, bpm=80,
         bars=["C2:4 D2:4 E2:4 F2:4", "G2:4 A2:4 B2:4 C3:4", "C3:4 B2:4 A2:4 G2:4", "F2:4 E2:4 D2:4 C2:4",
               "G1:4 A1:4 B1:4 C2:4", "D2:4 E2:4 F#2:4 G2:4", "G2:4 F#2:4 E2:4 D2:4", "C2:4 B1:4 A1:4 G1:4",
               "E1:4 F#1:4 G1:4 A1:4", "B1:4 C2:4 D2:4 E2:4", "E2:4 D2:4 C2:4 B1:4", "A1:4 G1:4 F#1:4 E1:4"],
         chords=["C", "", "", "", "G", "", "", "", "Em", "", "", ""],
         lage=[2] * 8 + [0] * 4, keys={4: 1}, secs={0: "C-Dur", 4: "G-Dur", 8: "e-Moll"}),
    dict(id="arpeggien", lage=[2, 2, 0, 0, 2, 2, 5, 5], title="Arpeggien: C, F, G7, Am", composer="Übung", cat="Übungen", level=2,
         source="eigene Übung: Dreiklänge auf und ab", license=OWN, sig="4/4", key=0, bpm=80,
         bars=["C2:4 E2:4 G2:4 C3:4", "C3:4 G2:4 E2:4 C2:4", "F1:4 A1:4 C2:4 F2:4", "F2:4 C2:4 A1:4 F1:4",
               "G1:4 B1:4 D2:4 F2:4", "F2:4 D2:4 B1:4 G1:4", "A1:4 C2:4 E2:4 A2:4", "A2:4 E2:4 C2:4 A1:4"],
         chords=["C", "C", "F", "F", "G7", "G7", "Am", "Am"]),
    # ---------- Funk (eigene Muster im Stil, keine Basslinien bekannter Songs) ----------
    dict(id="funk-achtel-pausen", title="Funk 1 – Achtel und Pausen", composer="Übung", cat="Funk", level=1,
         source="eigene Übung: kurze Töne, Pausen genau zählen", license=OWN, sig="4/4", key=1, bpm=90,
         bars=["E1:2 r:2 E1:2 G1:2 A1:2 r:2 B1:2 D2:2", "E1:2 r:2 E1:2 G1:2 A1:2 B1:2 r:4"] * 2
              + ["A1:2 r:2 A1:2 C#2:2 D2:2 r:2 E2:2 G2:2", "A1:2 r:2 A1:2 C#2:2 D2:2 E2:2 r:4",
                 "E1:2 r:2 E1:2 G1:2 A1:2 r:2 B1:2 D2:2", "E1:2 r:2 E1:2 G1:2 A1:2 B1:2 r:4"],
         chords=["Em7"] * 4 + ["A7", "A7", "Em7", "Em7"]),
    dict(id="funk-deadnotes", title="Funk 2 – Sechzehntel mit Dead Notes", composer="Übung", cat="Funk", level=2,
         source="eigene Übung: ✕ = Dead Note (Saite abdämpfen und anschlagen)", license=OWN, sig="4/4", key=1, bpm=85,
         bars=["E1:2 r:1 E1:1x E2:1 r:1 E1:1 E1:1x r:1 G1:1 A1:1 r:1 B1:1 r:1 D2:1 E2:1",
               "E1:2 r:1 E1:1x E2:1 r:1 E1:1 E1:1x r:2 D2:1 r:1 B1:2 A1:2"] * 2,
         chords=["Em7"] * 4),
    dict(id="funk-oktave-septime", title="Funk 3 – Oktave und Septime", composer="Übung", cat="Funk", level=2,
         source="eigene Übung: Grundton, Oktave, kleine Septime", license=OWN, sig="4/4", key=0, bpm=92,
         bars=["D2:1 r:1 D3:1 r:1 C3:1 r:1 D3:2 r:2 A2:1 C3:1 D2:2 D3:1 r:1",
               "G1:1 r:1 G2:1 r:1 F2:1 r:1 G2:2 r:2 D2:1 F2:1 G1:2 B1:2"] * 2,
         chords=["Dm7", "G7", "Dm7", "G7"]),
    dict(id="funk-synkopen", title="Funk 4 – Synkopen auf „e“ und „+“", composer="Übung", cat="Funk", level=3,
         source="eigene Übung: Töne zwischen den Schlägen, laut „1 e + a“ mitzählen", license=OWN, sig="4/4", key=-2, bpm=88,
         bars=["G1:1 r:2 G1:1 r:1 Bb1:1 r:1 C2:1 r:1 D2:1 r:1 F2:1 r:1 G2:1 F2:1 D2:1",
               "G1:1 r:2 G1:1x G1:1 r:1 G2:1 r:2 F2:1 r:1 D2:1 C2:2 Bb1:2"] * 2
              + ["C2:1 r:2 C2:1 r:1 E2:1 r:1 G2:1 r:1 Bb2:1 r:1 G2:1 E2:2 D2:2"] * 2
              + ["G1:1 r:2 G1:1 r:1 Bb1:1 r:1 C2:1 r:1 D2:1 r:1 F2:1 r:1 G2:1 F2:1 D2:1",
                 "G1:1 r:2 G1:1x G1:1 r:1 G2:1 r:2 F2:1 r:1 D2:1 C2:2 Bb1:2"],
         chords=["Gm7"] * 4 + ["C7", "C7", "Gm7", "Gm7"]),
    dict(id="disco-oktaven", title="Disco-Oktaven", composer="Übung", cat="Funk", level=2,
         source="eigene Übung: Achtel im Oktavsprung, Zeigefinger tief, kleiner Finger hoch", license=OWN, sig="4/4", key=0, bpm=112,
         bars=(["A1:2 A2:2 " * 4, "G1:2 G2:2 " * 4, "F1:2 F2:2 " * 4, "E1:2 E2:2 " * 4]
               + ["A1:2 A2:2 " * 4, "G1:2 G2:2 " * 4, "F1:2 F2:2 " * 4, "E1:2 E2:2 E1:2 E2:2 G#1:2 B1:2 D2:2 E2:2"]),
         chords=["Am", "G", "F", "E7"] * 2),
    dict(id="soul-groove", title="Soul-Groove mit Annäherungston", composer="Übung", cat="Funk", level=2,
         source="eigene Übung: punktierte Achtel, letzter Ton führt zum nächsten Grundton", license=OWN, sig="4/4", key=0, bpm=100,
         bars=["C2:3 C2:1 E2:2 G2:2 A2:4 G2:2 E2:2", "F1:3 F1:1 A1:2 C2:2 D2:4 C2:2 F#1:2",
               "G1:3 G1:1 B1:2 D2:2 E2:4 D2:2 B1:2", "C2:3 C2:1 E2:2 G2:2 A2:2 G2:2 F2:2 E2:1 D2:1",
               "C2:3 C2:1 E2:2 G2:2 A2:4 G2:2 E2:2", "F1:3 F1:1 A1:2 C2:2 D2:4 C2:2 F#1:2",
               "G1:3 G1:1 B1:2 D2:2 E2:4 D2:2 B1:2", "C2:4 G1:4 C2:8"],
         chords=["C", "F", "G", "C"] * 2),
    # ---------- Rock (eigene Muster im Stil) ----------
    dict(id="rock-viertel", title="Rock 1 – Viertel auf dem Grundton", composer="Übung", cat="Rock", level=1,
         source="eigene Übung: gleichmäßig, jeder Ton gleich laut", license=OWN, sig="4/4", key=3, bpm=100,
         bars=["A1:4 A1:4 A1:4 A1:4"] * 2 + ["D2:4 D2:4 D2:4 D2:4"] * 2 + ["E1:4 E1:4 E1:4 E1:4"] * 2
              + ["A1:4 A1:4 A1:4 A1:4", "A1:4 A1:4 A1:8"],
         chords=["A", "A", "D", "D", "E", "E", "A", "A"]),
    dict(id="rock-quinte-oktave", title="Rock 2 – Grundton, Quinte, Oktave", composer="Übung", cat="Rock", level=1,
         source="eigene Übung: ein Griffmuster für alle Akkorde", license=OWN, sig="4/4", key=1, bpm=105,
         bars=["E1:2 E1:2 B1:2 B1:2 E2:2 E2:2 B1:2 B1:2", "G1:2 G1:2 D2:2 D2:2 G2:2 G2:2 D2:2 D2:2",
               "A1:2 A1:2 E2:2 E2:2 A2:2 A2:2 E2:2 E2:2", "E1:2 E1:2 B1:2 B1:2 E2:2 E2:2 B1:2 B1:2",
               "E1:2 E1:2 B1:2 B1:2 E2:2 E2:2 B1:2 B1:2", "G1:2 G1:2 D2:2 D2:2 G2:2 G2:2 D2:2 D2:2",
               "A1:2 A1:2 E2:2 E2:2 A2:2 A2:2 E2:2 E2:2", "E1:2 E1:2 B1:2 B1:2 E2:8"],
         chords=["Em", "G", "A", "Em"] * 2),
    dict(id="rock-shuffle", title="Rock 3 – Shuffle (12-Takt in A)", composer="Übung", cat="Rock", level=2,
         source="eigene Übung: 12/8, lang–kurz; Grundton, Quinte, Sexte", license=OWN, sig="12/8", key=3, bpm=120,
         bars=blues({"A": "A1:4 A1:2 E2:4 E2:2 F#2:4 F#2:2 E2:4 E2:2",
                     "D": "D2:4 D2:2 A2:4 A2:2 B2:4 B2:2 A2:4 A2:2",
                     "E": "E1:4 E1:2 B1:4 B1:2 C#2:4 C#2:2 B1:4 B1:2"},
                    ["A", "A", "A", "A", "D", "D", "A", "A", "E", "D", "A", "E"]),
         chords=[c + "7" for c in ["A", "A", "A", "A", "D", "D", "A", "A", "E", "D", "A", "E"]]),
    dict(id="punk-achtel", title="Rock 4 – Punk-Achtel", composer="Übung", cat="Rock", level=2,
         source="eigene Übung: schnelle Achtel, nur Abschlag, Betonung auf 1 und 3", license=OWN, sig="4/4", key=2, bpm=150,
         bars=["D2:2a D2:2 D2:2 D2:2 A1:2a A1:2 A1:2 A1:2", "B1:2a B1:2 B1:2 B1:2 G1:2a G1:2 G1:2 G1:2"] * 3
              + ["D2:2a D2:2 D2:2 D2:2 A1:2a A1:2 A1:2 A1:2", "D2:4a r:4 D2:4a r:4"],
         chords=["D,A@8", "Bm,G@8"] * 3 + ["D,A@8", "D"]),
    dict(id="rock-galopp", title="Rock 5 – Galopp", composer="Übung", cat="Rock", level=3,
         source="eigene Übung: Achtel + zwei Sechzehntel, gleichmäßig wechselschlagen", license=OWN, sig="4/4", key=1, bpm=120,
         bars=["E1:2 E1:1 E1:1 " * 4] * 2 + ["C2:2 C2:1 C2:1 " * 4, "D2:2 D2:1 D2:1 " * 4] + ["E1:2 E1:1 E1:1 " * 4] * 2
              + ["C2:2 C2:1 C2:1 " * 4, "E1:2 E1:1 E1:1 E1:2 E1:1 E1:1 G1:2 G1:1 G1:1 A1:2 B1:1 B1:1"],
         chords=["Em", "Em", "C", "D", "Em", "Em", "C", "Em,G@8,A@12"]),
    dict(id="rock-ballade", title="Rock 6 – Ballade mit Durchgangstönen", composer="Übung", cat="Rock", level=2,
         source="eigene Übung: Basslinie läuft stufenweise abwärts", license=OWN, sig="4/4", key=0, bpm=72,
         bars=["C2:4 C2:2 C2:2 C2:2 C2:2 B1:4", "B1:4 B1:2 B1:2 B1:2 B1:2 B1:2 A1:2",
               "A1:4 A1:2 A1:2 A1:2 A1:2 G1:4", "F1:4 F1:2 F1:2 G1:4 G1:2 G1:2"] * 2 + ["C2:16"],
         chords=["C", "G", "Am", "F,G@8"] * 2 + ["C"]),
    # ---------- Jazz & Latin (eigene Übungen) ----------
    dict(id="bossa-grundton-quinte", title="Bossa Nova – Grundton und Quinte", composer="Übung", cat="Jazz & Latin", level=1,
         source="eigene Übung: punktierte Viertel + Achtel, Grundton dann Quinte", license=OWN, sig="4/4", key=1, bpm=120,
         bars=["A1:6 A1:2 E2:6 E2:2", "D2:6 D2:2 A1:6 A1:2", "G1:6 G1:2 D2:6 D2:2", "C2:6 C2:2 G1:6 G1:2"] * 2,
         chords=["Am7", "D7", "Gmaj7", "Cmaj7"] * 2),
    dict(id="jazz-2-feel-blues-f", title="Jazz-Blues in F – Halbe (2-Feel)", composer="Übung", cat="Jazz & Latin", level=1,
         source="eigene Übung: je Takt Grundton und Quinte als Halbe", license=OWN, sig="4/4", key=-1, bpm=100,
         bars=[{"F7": "F1:8 C2:8", "Bb7": "Bb1:8 F1:8", "D7": "D2:8 A1:8", "Gm7": "G1:8 D2:8", "C7": "C2:8 G1:8"}[c] for c in ['F7', 'Bb7', 'F7', 'F7', 'Bb7', 'Bb7', 'F7', 'D7', 'Gm7', 'C7', 'F7', 'C7']],
         chords=['F7', 'Bb7', 'F7', 'F7', 'Bb7', 'Bb7', 'F7', 'D7', 'Gm7', 'C7', 'F7', 'C7']),
    dict(id="tumbao", title="Tumbao – Töne auf 2+ und 4", composer="Übung", cat="Jazz & Latin", level=2,
         source="eigene Übung im Latin-Stil: Schlag 1 bleibt frei, laut mitzählen", license=OWN, sig="4/4", key=0, bpm=90,
         bars=["r:6 C2:6 G1:4", "r:6 G1:6 D2:4"] * 4,
         chords=["C", "G7"] * 4),
    dict(id="ii-v-i-f-walking", title="II–V–I in F – Walking Bass", composer="Übung", cat="Jazz & Latin", level=2,
         source="eigene Übung: Viertel, Akkordtöne und Annäherung an den nächsten Grundton", license=OWN, sig="4/4", key=-1, bpm=100,
         bars=["G1:4 A1:4 Bb1:4 B1:4", "C2:4 E2:4 G2:4 Gb2:4", "F2:4 E2:4 C2:4 A1:4", "F1:4 A1:4 C2:4 F#1:4",
               "G1:4 D2:4 Bb1:4 Db2:4", "C2:4 Bb1:4 G1:4 E1:4", "F1:4 A1:4 C2:4 E2:4", "F2:16"],
         chords=["Gm7", "C7", "Fmaj7", "Fmaj7", "Gm7", "C7", "Fmaj7", "Fmaj7"]),
    dict(id="jazz-blues-f-walking", griffe=True, title="Jazz-Blues in F – Walking Bass", composer="Übung", cat="Jazz & Latin", level=3,
         source="eigene Übung: 12 Takte, Viertel, chromatische Annäherung", license=OWN, sig="4/4", key=-1, bpm=110,
         bars=["F1:4 A1:4 C2:4 B1:4", "Bb1:4 D2:4 F2:4 E2:4", "F2:4 Eb2:4 C2:4 A1:4", "F1:4 G1:4 Ab1:4 A1:4",
               "Bb1:4 C2:4 D2:4 F2:4", "Ab2:4 F2:4 D2:4 E2:4", "F2:4 C2:4 A1:4 C2:4", "D2:4 F#2:4 A2:4 Ab2:4",
               "G2:4 F2:4 D2:4 Bb1:4", "C2:4 Bb1:4 G1:4 E1:4", "F1:4 A1:4 C2:4 D2:4", "C2:4 E2:4 G2:4 Gb2:4"],
         chords=['F7', 'Bb7', 'F7', 'F7', 'Bb7', 'Bb7', 'F7', 'D7', 'Gm7', 'C7', 'F7', 'C7']),
    # ---------- Tuolen (eigene Übungen): Quintolen im Wechsel mit Triolen, Sechzehnteln, Sextolen ----------
    dict(id="quintolen-1", griffe=True, title="Quintolen 1 – Vierer und Fünfer im Wechsel", composer="Übung", cat="Übungen", level=2,
         source="eigene Übung: Schlag für Schlag 4 Sechzehntel, dann 5 (Quintole); zählen „1 e + e 2 ka di mi ti“", license=OWN,
         sig="4/4", key=0, bpm=60,
         bars=["C2:1 D2:1 E2:1 F2:1 5{G2,F2,E2,D2,C2} C2:1 D2:1 E2:1 F2:1 5{G2,F2,E2,D2,C2}",
               "F1:1 A1:1 C2:1 A1:1 5{F1,G1,A1,B1,C2} C2:1 A1:1 G1:1 F1:1 5{F1,G1,A1,G1,F1}",
               "G1:1 B1:1 D2:1 B1:1 5{G1,A1,B1,C2,D2} D2:1 C2:1 B1:1 A1:1 5{G1,A1,B1,A1,G1}",
               "C2:1 E2:1 G2:1 E2:1 5{C2,D2,E2,F2,G2} 5{G2,F2,E2,D2,C2} C2:4"] * 2,
         chords=["C", "F", "G", "C"] * 2),
    dict(id="quintolen-2", griffe=True, title="Quintolen 2 – Wechsel 3, 4, 5, 6", composer="Übung", cat="Übungen", level=3,
         source="eigene Übung: jeder Schlag eine andere Unterteilung (Triole, Sechzehntel, Quintole, Sextole)", license=OWN,
         sig="4/4", key=0, bpm=56,
         bars=["3{A1,C2,E2} A1:1 C2:1 E2:1 G2:1 5{A2,G2,E2,D2,C2} 6{A1,C2,E2,A2,E2,C2}",
               "3{F1,A1,C2} F1:1 A1:1 C2:1 E2:1 5{F2,E2,C2,A1,G1} 6{F1,A1,C2,F2,C2,A1}",
               "3{C2,E2,G2} C2:1 E2:1 G2:1 B2:1 5{C3,B2,G2,E2,D2} 6{C2,E2,G2,C3,G2,E2}",
               "3{G1,B1,D2} G1:1 B1:1 D2:1 F2:1 5{G2,F2,D2,B1,A1} 6{G1,B1,D2,G2,D2,B1}",
               "5{A1,B1,C2,D2,E2} 3{A2,E2,C2} 6{A1,C2,E2,A2,E2,C2} A1:1 C2:1 E2:1 C2:1",
               "5{F1,G1,A1,B1,C2} 3{F2,C2,A1} 6{F1,A1,C2,F2,C2,A1} F1:1 A1:1 C2:1 A1:1",
               "5{C2,D2,E2,F2,G2} 3{C3,G2,E2} 6{C2,E2,G2,C3,G2,E2} C2:1 E2:1 G2:1 E2:1",
               "5{G1,A1,B1,C2,D2} 3{G2,D2,B1} 6{G1,B1,D2,G2,D2,B1} G1:1 B1:1 D2:1 E2:1"],
         chords=["Am", "F", "C", "G"] * 2),
    dict(id="quintolen-3", griffe=True, title="Quintolen 3 – Groove mit Pausen und längeren Werten", composer="Übung", cat="Übungen", level=3,
         source="eigene Übung: Quintolen mit Pause und Achtel-Quintolen (2+1+1+1, 1+1+2+1), dazu Sextole und Triole", license=OWN,
         sig="4/4", key=-1, bpm=66,
         bars=["D2:4 5{D3:2,r,C3,A2} D2:2 r:2 5{F2,G2,A2:2,C3}",
               "Bb1:4 5{Bb2:2,r,A2,F2} Bb1:2 r:2 5{D2,F2,G2:2,A2}",
               "C2:4 5{C3:2,r,Bb2,G2} C2:2 r:2 6{E2,G2,C3,G2,E2,C2}",
               "A1:4 3{A1,C#2,E2} 6{G2,E2,C#2,A1,C#2,E2} 5{A2:2,G2,E2:2}"] * 2,
         chords=["Dm", "Bb", "C", "A7"] * 2),
    # ---------- Ungerade Takte (eigene Übungen) ----------
    dict(id="walzer-3-4", title="Walzer – Grundton auf 1", composer="Übung", cat="Ungerade Takte", level=1,
         source="eigene Übung: 3/4, Grundton auf 1, Quinte auf 3", license=OWN, sig="3/4", key=0, bpm=100,
         bars=["C2:4 r:4 G1:4", "G1:4 r:4 D2:4", "G1:4 r:4 D2:4", "C2:4 r:4 G1:4", "F1:4 r:4 C2:4", "C2:4 r:4 G1:4", "G1:4 r:4 D2:4", "C2:12"],
         chords=["C", "G7", "G7", "C", "F", "C", "G7", "C"]),
    dict(id="ballade-6-8", griffe=True, title="6/8-Ballade", composer="Übung", cat="Ungerade Takte", level=1,
         source="eigene Übung: zwei Schläge je Takt (je drei Achtel)", license=OWN, sig="6/8", key=0, bpm=80,
         bars=["C2:6 G1:6", "A1:6 E2:6", "F1:6 C2:6", "G1:6 D2:6"] * 2 + ["C2:12"],
         chords=["C", "Am", "F", "G"] * 2 + ["C"]),
    dict(id="groove-5-4", griffe=True, title="5/4-Groove in d-Moll", composer="Übung", cat="Ungerade Takte", level=2,
         source="eigene Übung: 3 + 2 Schläge, laut „1 2 3 1 2“ zählen", license=OWN, sig="5/4", key=-1, bpm=100,
         bars=["D2:4 D2:2 A1:2 C2:4 D2:4 r:4", "Bb1:4 Bb1:2 F1:2 A1:4 Bb1:4 r:4"] * 4,
         chords=["Dm", "Bb"] * 4),
    dict(id="groove-7-8", title="7/8-Groove (2 + 2 + 3)", composer="Übung", cat="Ungerade Takte", level=3,
         source="eigene Übung: Achtel in Gruppen 2 + 2 + 3, „1 2 1 2 1 2 3“", license=OWN, sig="7/8", key=1, bpm=120,
         bars=["E1:4 E2:4 E1:2 G1:2 A1:2", "A1:4 A2:4 A1:2 G1:2 E1:2"] * 4,
         chords=["Em", "A"] * 4),
]


CELLO = ("Werk gemeinfrei; Tonhöhen und Rhythmus aus dem music21-Korpus übernommen, "
         "für diese App neu gesetzt: CC0 (frei nutzbar)")
KATS = ["Tonleitern", "Lieder", "Klassik", "Funk", "Rock", "Jazz & Latin", "Ungerade Takte", "Übungen", "Gesang & Klavier", "Gitarre"]


def shift_oct(bars, n):
    """Kurzschrift um n Oktaven verschieben (für Melodie-/Gitarrenfassungen der Lieder)."""
    out = []
    for bar in bars:
        toks = []
        for tok in bar.split():
            p, rest = tok.split(":")
            if p != "r":
                p = "+".join(q.rstrip("0123456789") + str(int(q[len(q.rstrip("0123456789")):]) + n) for q in p.split("+"))
            toks.append(p + ":" + rest)
        out.append(" ".join(toks))
    return out


def fassung(src_id, new_id, title, cat, inst, octs, level=None, source=None):
    q = next(x for x in PIECES if x["id"] == src_id)
    return dict(q, id=new_id, title=title, cat=cat, inst=inst, bars=shift_oct(q["bars"], octs),
                level=level or q["level"], source=source or q["source"])


MEL = "Gesang & Klavier"
GIT = "Gitarre"
EXTRA = [
    fassung("alle-meine-entchen", "mel-alle-meine-entchen", "Alle meine Entchen – Melodie", MEL, "voice", 2),
    fassung("haenschen-klein", "mel-haenschen-klein", "Hänschen klein – Melodie", MEL, "voice", 2),
    fassung("bruder-jakob", "mel-bruder-jakob", "Bruder Jakob – Melodie", MEL, "voice", 2),
    fassung("amazing-grace", "mel-amazing-grace", "Amazing Grace – Melodie", MEL, "voice", 2),
    fassung("ode-an-die-freude", "mel-ode-an-die-freude", "Ode an die Freude – Melodie", MEL, "voice", 2),
    dict(id="mel-ah-vous-dirai-je", title="Ah, vous dirai-je, Maman – Melodie", composer="Volksweise (18. Jh.), bekannt durch Mozarts Variationen KV 265",
         cat=MEL, level=1, inst="voice", source="französisches Volkslied; deutsch u. a. „Morgen kommt der Weihnachtsmann“", license=PD,
         sig="4/4", key=0, bpm=96,
         bars=["C4:4 C4:4 G4:4 G4:4", "A4:4 A4:4 G4:8", "F4:4 F4:4 E4:4 E4:4", "D4:4 D4:4 C4:8",
               "G4:4 G4:4 F4:4 F4:4", "E4:4 E4:4 D4:8", "G4:4 G4:4 F4:4 F4:4", "E4:4 E4:4 D4:8",
               "C4:4 C4:4 G4:4 G4:4", "A4:4 A4:4 G4:8", "F4:4 F4:4 E4:4 E4:4", "D4:4 D4:4 C4:8"],
         chords=["C", "F,C@8", "F,C@8", "G,C@8", "C,F@8", "C,G@8", "C,F@8", "C,G@8", "C", "F,C@8", "F,C@8", "G,C@8"]),
    dict(id="klav-menuett-g", title="Menuett in G (Anfang)", composer="Christian Petzold (1677–1733), überliefert im Notenbüchlein für Anna Magdalena Bach",
         cat=MEL, level=2, inst="piano", source="BWV Anh. 114, Takte 1–8, Melodie der rechten Hand", license=PD,
         sig="3/4", key=1, bpm=100,
         bars=["D5:4 G4:2 A4:2 B4:2 C5:2", "D5:4 G4:4 G4:4", "E5:4 C5:2 D5:2 E5:2 F#5:2", "G5:4 G4:4 G4:4",
               "C5:4 D5:2 C5:2 B4:2 A4:2", "B4:4 C5:2 B4:2 A4:2 G4:2", "F#4:4 G4:2 A4:2 B4:2 G4:2", "A4:12"],
         chords=["G", "G", "C", "G", "C", "G", "D", "D"]),
    dict(id="klav-fuer-elise", title="Für Elise (Anfang)", composer="Ludwig van Beethoven (1770–1827)",
         cat=MEL, level=3, inst="piano", source="WoO 59, Thema (Takte 1–8 mit Auftakt), rechte und linke Hand in einer Stimme", license=PD,
         sig="3/8", key=0, bpm=60,
         bars=["r:4 E5:1 D#5:1", "E5:1 D#5:1 E5:1 B4:1 D5:1 C5:1", "A4:2 r:1 C4:1 E4:1 A4:1", "B4:2 r:1 E4:1 G#4:1 B4:1",
               "C5:2 r:1 E4:1 E5:1 D#5:1", "E5:1 D#5:1 E5:1 B4:1 D5:1 C5:1", "A4:2 r:1 C4:1 E4:1 A4:1", "B4:2 r:1 E4:1 C5:1 B4:1", "A4:2 r:4"],
         chords=["", "Am", "Am", "E", "Am", "Am", "Am", "E", "Am"]),
    fassung("ode-an-die-freude", "git-ode-an-die-freude", "Ode an die Freude – Gitarre", GIT, "guitar", 1,
            source="Thema aus der 9. Sinfonie, als Gitarrenmelodie (klingt eine Oktave tiefer als notiert)"),
    fassung("alle-meine-entchen", "git-alle-meine-entchen", "Alle meine Entchen – Gitarre", GIT, "guitar", 1),
    dict(id="git-zupfen-c-am-f-g", title="Zupfmuster C – Am – F – G", composer="Übung", cat=GIT, level=1, inst="guitar",
         source="eigene Übung: Bass auf dem Schlag, dann G-, H-, e-Saite", license=OWN, sig="4/4", key=0, bpm=80,
         bars=["C3:2 G3:2 C4:2 E4:2 G2:2 G3:2 C4:2 E4:2", "A2:2 A3:2 C4:2 E4:2 E2:2 A3:2 C4:2 E4:2",
               "F2:2 A3:2 C4:2 F4:2 C3:2 A3:2 C4:2 F4:2", "G2:2 G3:2 B3:2 G4:2 D3:2 G3:2 B3:2 G4:2"] * 2,
         chords=["C", "Am", "F", "G"] * 2),
    dict(id="git-arpeggio-am-dm-e", title="Arpeggio Am – Dm – E", composer="Übung", cat=GIT, level=2, inst="guitar",
         source="eigene Übung: Dreiklänge aufwärts und abwärts in Achteln", license=OWN, sig="4/4", key=0, bpm=80,
         bars=["A2:2 E3:2 A3:2 C4:2 E4:2 C4:2 A3:2 E3:2", "D3:2 A3:2 D4:2 F4:2 A4:2 F4:2 D4:2 A3:2",
               "E2:2 B2:2 E3:2 G#3:2 B3:2 G#3:2 E3:2 B2:2", "A2:2 E3:2 A3:2 C4:2 A3:8"],
         chords=["Am", "Dm", "E", "Am"]),
    dict(id="git-powerchord-riff-e", title="Powerchord-Riff in E", composer="Übung", cat=GIT, level=2, inst="guitar",
         source="eigene Übung: Quint-Griffe auf der E- und A-Saite", license=OWN, sig="4/4", key=1, bpm=110,
         bars=["E2+B2+E3:2 E2+B2+E3:2 E2+B2+E3:2 E2+B2+E3:2 G2+D3+G3:2 G2+D3+G3:2 A2+E3+A3:2 A2+E3+A3:2",
               "E2+B2+E3:2 E2+B2+E3:2 E2+B2+E3:2 E2+B2+E3:2 C3+G3+C4:2 C3+G3+C4:2 B2+F#3+B3:4"] * 2,
         chords=["E5,G5@8,A5@12", "E5,C5@8,B5@12"] * 2),
]


TL = "Tonleitern"


def auf_ab(tn, n=4):
    """Tonleiter über eine Oktave auf und ab; n = Notenlänge in Sechzehnteln, letzter Ton füllt den Takt."""
    ab = tn.split()
    seq = ab + ab[-2::-1]                       # 15 Töne, Schlusston doppelt so lang
    tok = ["%s:%d" % (x, n) for x in seq[:-1]] + ["%s:%d" % (seq[-1], 2 * n)]
    je = 16 // n
    return [" ".join(tok[i:i + je]) for i in range(0, len(tok), je)]


def tl(id, title, level, source, bars, **k):
    return dict(dict(id=id, title=title, composer="Übung", cat=TL, level=level, source="eigene Übung: " + source, license=OWN,
                     sig="4/4", key=0, bpm=70, bars=bars), **k)


TONLEITERN = [
    tl("tl-dur-c", "Dur 1 – C-Dur, eine Oktave", 1, "Grundton mit dem Mittelfinger (A-Saite, Bund 3), ein Finger je Bund",
       auf_ab("C2 D2 E2 F2 G2 A2 B2 C3"), lage=2, chords=["C"]),
    tl("tl-dur-g", "Dur 2 – G-Dur, gleiches Griffbild", 1, "dasselbe Griffbild eine Saite tiefer (E-Saite, Bund 3)",
       auf_ab("G1 A1 B1 C2 D2 E2 F#2 G2"), lage=2, key=1, chords=["G"]),
    tl("tl-moll-a", "Moll 1 – a-Moll, eine Oktave", 1, "Grundton mit dem Zeigefinger (E-Saite, Bund 5), natürliches Moll",
       auf_ab("A1 B1 C2 D2 E2 F2 G2 A2"), lage=5, chords=["Am"]),
    tl("tl-moll-e", "Moll 2 – e-Moll, gleiches Griffbild", 1, "dasselbe Griffbild eine Saite höher (A-Saite, Bund 7)",
       auf_ab("E2 F#2 G2 A2 B2 C3 D3 E3"), lage=7, key=1, chords=["Em"]),
    tl("tl-dur-moll", "Dur oder Moll? – C-Dur und c-Moll", 2, "gleicher Grundton; Terz, Sexte und Septime liegen in Moll einen Bund tiefer",
       auf_ab("C2 D2 E2 F2 G2 A2 B2 C3") + auf_ab("C2 D2 Eb2 F2 G2 Ab2 Bb2 C3"), lage=[2] * 4 + [3] * 4,
       keys={4: -3}, secs={0: "C-Dur", 4: "c-Moll"}, chords=["C", "", "", "", "Cm"]),
    tl("tl-dur-vier", "Dur 3 – F, C, G, D in Achteln", 2, "vier Tonarten, ein Griffbild; F-Dur nutzt leere Saiten",
       auf_ab("F1 G1 A1 Bb1 C2 D2 E2 F2", 2) + auf_ab("C2 D2 E2 F2 G2 A2 B2 C3", 2)
       + auf_ab("G1 A1 B1 C2 D2 E2 F#2 G2", 2) + auf_ab("D2 E2 F#2 G2 A2 B2 C#3 D3", 2),
       lage=[0, 0, 2, 2, 2, 2, 4, 4], key=-1, keys={2: 0, 4: 1, 6: 2},
       secs={0: "F-Dur", 2: "C-Dur", 4: "G-Dur", 6: "D-Dur"}, chords=["F", "", "C", "", "G", "", "D"]),
    tl("tl-moll-vier", "Moll 3 – g, d, a, e in Achteln", 2, "vier Tonarten, ein Griffbild, natürliches Moll",
       auf_ab("G1 A1 Bb1 C2 D2 Eb2 F2 G2", 2) + auf_ab("D2 E2 F2 G2 A2 Bb2 C3 D3", 2)
       + auf_ab("A1 B1 C2 D2 E2 F2 G2 A2", 2) + auf_ab("E2 F#2 G2 A2 B2 C3 D3 E3", 2),
       lage=[3, 3, 5, 5, 5, 5, 7, 7], key=-2, keys={2: -1, 4: 0, 6: 1},
       secs={0: "g-Moll", 2: "d-Moll", 4: "a-Moll", 6: "e-Moll"}, chords=["Gm", "", "Dm", "", "Am", "", "Em"]),
    tl("tl-dur-terzen", "Dur 4 – C-Dur in Terzen", 2, "immer einen Ton überspringen: 1–3, 2–4, 3–5 …",
       ["C2:2 E2:2 D2:2 F2:2 E2:2 G2:2 F2:2 A2:2", "G2:2 B2:2 A2:2 C3:2 C3:8",
        "C3:2 A2:2 B2:2 G2:2 A2:2 F2:2 G2:2 E2:2", "F2:2 D2:2 E2:2 C2:2 C2:8"], lage=2, chords=["C"]),
    tl("tl-moll-terzen", "Moll 4 – a-Moll in Terzen", 2, "immer einen Ton überspringen: 1–3, 2–4, 3–5 …",
       ["A1:2 C2:2 B1:2 D2:2 C2:2 E2:2 D2:2 F2:2", "E2:2 G2:2 F2:2 A2:2 A2:8",
        "A2:2 F2:2 G2:2 E2:2 F2:2 D2:2 E2:2 C2:2", "D2:2 B1:2 C2:2 A1:2 A1:8"], lage=5, chords=["Am"]),
    tl("tl-dur-linie", "Dur in der Basslinie – C, F, G", 2, "Töne der C-Dur-Tonleiter als Begleitung",
       ["C2:4 D2:2 E2:2 G2:4 E2:4", "F2:4 G2:2 A2:2 C3:4 A2:4", "G2:4 A2:2 G2:2 F2:4 D2:4", "C2:4 E2:2 G2:2 C2:8"] * 2,
       lage=2, chords=["C", "F", "G", "C"] * 2, bpm=80),
    tl("tl-moll-linie", "Moll in der Basslinie – Am, Dm, Em", 2, "Töne der a-Moll-Tonleiter als Begleitung",
       ["A1:4 B1:2 C2:2 E2:4 C2:4", "D2:4 E2:2 F2:2 A2:4 F2:4", "E2:4 F2:2 E2:2 D2:4 B1:4", "A1:4 C2:2 E2:2 A1:8"] * 2,
       lage=5, chords=["Am", "Dm", "Em", "Am"] * 2, bpm=80),
    tl("tl-moll-harmonisch", "Moll 5 – a-Moll harmonisch", 3, "7. Stufe erhöht (Gis); großer Schritt F–Gis",
       auf_ab("A1 B1 C2 D2 E2 F2 G#2 A2"), lage=5, chords=["Am"]),
    tl("tl-moll-melodisch", "Moll 6 – a-Moll melodisch", 3, "aufwärts mit Fis und Gis, abwärts natürliches Moll",
       ["A1:4 B1:4 C2:4 D2:4", "E2:4 F#2:4 G#2:4 A2:4", "G2:4 F2:4 E2:4 D2:4", "C2:4 B1:4 A1:8"], lage=5, chords=["Am"]),
]


def alle_stuecke():
    """Eigene Stücke plus Cello-Auszüge (tools/cello_auszuege.json, erzeugt mit tools/cello_auszuege.py)."""
    ps = TONLEITERN + list(PIECES) + EXTRA
    fn = os.path.join(os.path.dirname(__file__), "cello_auszuege.json")
    if os.path.exists(fn):
        for c in json.load(open(fn, encoding="utf-8")):
            ps.append(dict(c, license=CELLO))
    return sorted(ps, key=lambda p: (KATS.index(p["cat"]), p["level"]))  # nach Kategorie, dann leicht → schwer


def main():
    os.makedirs("lib", exist_ok=True)
    idx = []
    for p in alle_stuecke():
        fn = p["id"] + ".musicxml"
        with open(os.path.join("lib", fn), "w", encoding="utf-8") as f:
            f.write(score(p))
        idx.append({k: p[k] for k in ("id", "title", "composer", "cat", "level", "source", "license")} | {"file": fn, "inst": p.get("inst", "bass")})
    with open("lib/index.json", "w", encoding="utf-8") as f:
        json.dump({"version": 4, "pieces": idx}, f, ensure_ascii=False, indent=1)
    print(len(idx), "Stücke geschrieben")


if __name__ == "__main__":
    main()
