# omr – Training der kleinen Netze für „Abzeichnen“

Werkzeuge, mit denen die drei kleinen Netze der App (NNP Köpfe/Striche/Pausen, NNA Vorzeichen, NNT Taktangaben) trainiert und gemessen werden. Läuft nicht in der App, nur auf einem Rechner mit Python.

Benötigt: `pip install verovio cairosvg opencv-python-headless torch playwright` und Chromium für Playwright.

## Ablauf

1. **Seiten erzeugen** – `python3 gen.py trP 0 900` (Foto-Verfremdung) und `python3 gen.py trC 0 250 --clean` (sauber). Verovio setzt zufällige Bassschlüssel-Takte in fünf Notenschriften (Leipzig, Bravura, Gootville, Leland, Petaluma); dazu Grundwahrheit als JSON (Köpfe mit Tonhöhe/Länge/Punkt/Vorzeichen, Pausen, Taktstriche, Tonart, Taktangaben).
2. **Testfassung der App** – `python3 mktest.py ../index.html test.html` hängt einen Zugriffspunkt `window.__T` an (nur für die Messung).
3. **Ausschnitte** – `python3 extract.py trP eA.npz 0 400` lässt die echte App-Vorverarbeitung im Headless-Chromium laufen (Notenzeilen, Kandidaten) und schneidet die Ausschnitte exakt wie `tcPatch` aus. Gespeichert wird zu jedem Kandidaten auch der Abstand zum nächsten echten Zeichen.
4. **Training** – `python3 train.py 1 eA.npz,eB.npz,eC.npz valP2.npz n1.json` (Netz 2/3 entsprechend). 8-Bit-Quantisierung wird in den letzten Epochen mittrainiert (QAT), Export im App-Format.
5. **Messen** – `python3 evaluate.py testP weights.json` lässt die komplette Erkennung der App laufen und vergleicht mit der Grundwahrheit.
6. **Einbauen** – `python3 einbauen.py ../index.html weights.json`.

Keine Fotos oder Noten des Nutzers ins Repo legen (Urheberrecht).
