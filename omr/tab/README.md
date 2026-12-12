# Tab-Ziffern (Netz NND)

Kleines Netz für die Bundzahlen in Tabulaturen (Klassen 0–9 und „keine Ziffer“), Eingabe 16 × 16 Punkte (1,1 Linienabstände um die Ziffer, Ausschnitt wie `tcPatchD`).

1. Künstliche Ziffern erzeugen: `python3 gen_ziffern.py syn1.npz 40000 11` (mehrmals mit anderem Startwert, dazu ein Prüfsatz). Schriften: alle passenden Systemschriften (ca. 140), mit Linien, Nachbarziffern (zweistellige Bünde), Unschärfe, Rauschen; Gegenbeispiele: Buchstaben (T A B, h, p, x …), halbe Ziffern, Notenköpfe, leere Linien.
2. Trainieren: `python3 train_ziffern.py syn1.npz,syn2.npz,syn3.npz,syn4.npz synval.npz d1 12` → `d1.json` (App-Format, 8 Bit, QAT in den letzten Epochen).
3. In `index.html` die Zeile `/*NND*/var NND=…;` ersetzen.

Stand 12.12.2026: nur künstliche Daten; Prüfung an echten Fotos (Money-Seite 58/58 Ziffern; Cello-Suite S. 144–147, 12 Fotos: Tonhöhen über Tab-Abgleich 89,8 → 98,5 %, gemessen mit `vergleich_referenz.py` gegen die MIDI-Referenz). Fotos nicht ins Repo legen.
