# Trainingsdaten aus gemeinfreien Stücken (Stand 12.12.2026)

Quellen (Partituren CC0 1.0, nur geladen, nicht im Repo):
- OpenScore String Quartets – https://github.com/OpenScore/StringQuartets (Cellostimmen)
- OpenScore Lieder – https://github.com/OpenScore/Lieder (linke Klavierhand im Bassschlüssel)
- Hauptstimme (Mark Gotham) – https://github.com/MarkGotham/Hauptstimme (nur vollständige Partituren; `*_melody.mxl` und Annotationen nicht, da CC BY-SA)
Zusätzlich gefiltert: nur Komponistinnen/Komponisten mit Todesjahr ≤ 1955 laut `data/composers.yaml` der Repos (in Deutschland 70 Jahre nach dem Tod gemeinfrei, § 64 UrhG); unbekannte werden ausgelassen.
Dank an OpenScore und Mark Gotham.

Ablauf:
1. `pool.py pool.json 120 1` – Takte im Bassschlüssel als Ereignislisten (danach Filter nach Todesjahr).
2. `gen2.py pool_ok.json OUT START N [--clean] [--sixt]` – Seiten wie `../gen.py`, dazu Fingersätze, Bögen, Tab-Zeile mit Bundzahlen, tiefe Lagen; `--sixt` schreibt die Hälfte der Stücke in Sechzehntel-Brechungen um (Cello-Suiten-Stil).
3. `../extract.py` und `../train.py 1 … --init ../index.html` (Feinabstimmung), `digext.py` für Ziffern-Ausschnitte (Netz NND, `../tab/`).
Alles mit festen Startwerten → gleiche Daten bei gleichen Programmversionen (verovio 6.4.1, music21 10.5.2).
