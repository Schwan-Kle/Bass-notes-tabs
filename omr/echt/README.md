# Echte Fotos mit bekannter Lösung (Grundwahrheit)

Vorgehen für Fotos bekannter, gemeinfreier Stücke (z. B. Bach, Cello-Suite 1, Präludium):
1. `ref2.py` liest eine Referenz (MIDI) und schreibt `ref.json` (Tonhöhe als Notenposition `p`, Länge, Akkorde; Be-Töne mit Alternative).
2. App-Erkennung je Foto als `NAME.det.json` (Harness, `full=True`).
3. `gt5.py NAME…` ordnet die erwartete Tonfolge je Notenzeile den Kopf-Kandidaten der App zu (monotone Zuordnung, Tonhöhe muss passen, Oktavabweichung der Ausgabe nur bei erkannten Köpfen), verfolgt die Notenlinien selbst (`trace.py`), ergänzt Taktstriche, Vorzeichen- und Tonartpositionen und zeichnet ein Kontrollbild `NAME.ov.jpg` (grün = gefunden, rot = geschätzt).
4. Kontrollbild ansehen; falsche Zeilen ausschließen bzw. einzelne Stellen in `FIX` korrigieren.
5. Ergebnis im Format von `gen.py` → `extract.py` (berücksichtigt `ign`-Zonen: Fingersätze/Warnvorzeichen werden nicht als Negativbeispiele für Netz 2 genutzt) → `train.py --init` (Nachtraining).

Die Fotos selbst (geschützte Ausgaben) kommen nicht ins Repo. Pfade in den Skripten zeigen auf die Arbeitsumgebung.
