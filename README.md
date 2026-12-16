# Bass-Tab Übungsplayer

Web-App zum Eintippen, Abspielen und Üben von Noten und Tabs: Bass, Gitarre, Klavier, Gesang und Schlagzeug, auch mehrere Spuren pro Stück. Mit Metronom, Schleife, Übe-Tempo, Notenlese-Training, MusicXML-Import und PDF-Druck. Läuft offline.

**Adresse:** https://schwan-kle.github.io/bass-notes-tabs/

## Installieren
- **Android/Tablet:** Adresse in Chrome öffnen → ⋮ → „App installieren“.
- **PC:** Adresse in Chrome oder Edge öffnen → Installieren-Symbol in der Adresszeile.
- **Updates** kommen automatisch beim nächsten Öffnen mit Internet (App ggf. ganz schließen und neu öffnen).

## Bedienung
- **☰ Stücke:** Suche ab dem ersten Buchstaben über eigene Stücke und Bibliothek; Reiter Lernen (Lerne ich, Merkliste, Kann ich, Auffrischen, Vorschläge), Bibliothek, Meine Stücke.
- **Abspielen und Bearbeiten sind getrennt:** Stücke öffnen sich gesperrt zum Abspielen; „Bearbeiten“ schaltet die Eingabe ein, „Fertig“ beendet sie (mit „Verwerfen“).

## Daten sichern
- Stücke werden automatisch im Gerät gespeichert, getrennt je Gerät und Browser.
- Websitedaten der App nicht löschen, sonst sind die Stücke weg.
- Sichern und Übertragen auf ein anderes Gerät: ☰ → „Alle Stücke sichern (Backup-Datei)“, auf dem anderen Gerät „Datei öffnen“.
- Fotos (📷 Vorlage) und Audio-Aufnahmen sind **nicht** im Backup enthalten.

## Dateien
`index.html` (die ganze App), `manifest.json`, `sw.js` (Offline-Speicher, Cache-Version bei jeder Änderung hochzählen), `icon-192.png`, `icon-512.png`, `.nojekyll`.

## Bibliothek
☰ → Reiter „Bibliothek“: 77 mitgelieferte Stücke als MusicXML in `lib/`, Liste in `lib/index.json` (mit Instrument je Stück), nach Stil und von leicht nach schwer sortiert, dazu Links zu Seiten mit freien MusicXML-Noten. Kategorien: Tonleitern (Dur und Moll), Lieder, Klassik (u. a. Cello-Auszüge), Funk, Rock, Jazz & Latin, ungerade Takte, Übungen (Bass), Gesang & Klavier, Gitarre. Erzeugt mit `python3 tools/bibliothek.py`.
Erzeugt werden die Dateien mit `python3 tools/bibliothek.py` (Stücke dort eintragen, dann Cache-Version in `sw.js` hochzählen).

## Inhalte und Rechte
- Lieder und Klassik: nur gemeinfreie Melodien (Komponist über 70 Jahre tot bzw. traditionell), eigener Notensatz ohne Vorlage einer fremden Ausgabe, ohne Liedtexte.
- Übungen: eigene Muster.
- Notensatz der Bibliothek: CC0 (frei nutzbar). Quelle und Lizenz stehen je Stück in der App und in `lib/index.json`.
- Eigene Stücke und importierte Dateien bleiben auf dem Gerät.

## Windows-Programm
Neben der installierbaren Web-App gibt es ein eigenständiges Windows-Programm (Tauri, nutzt den in Windows eingebauten Edge-WebView2).
- **Herunterladen:** https://github.com/Schwan-Kle/bass-notes-tabs/releases/tag/windows-app → `Bass-Tab-Setup.exe` → installieren. Windows-Warnung („Der Computer wurde geschützt“): „Weitere Informationen“ → „Trotzdem ausführen“ (Programm ist nicht signiert).
- **Entstehung:** GitHub Actions (`.github/workflows/windows-app.yml`) baut bei jeder Änderung an `index.html`/`lib/` automatisch neu; Version = 1.0.<Cache-Nummer aus sw.js>. Code des Programmrahmens in `src-tauri/`.
- **Updates:** nicht automatisch – neue `Bass-Tab-Setup.exe` laden und drüberinstallieren, Stücke bleiben erhalten.
- **Daten:** eigener Speicher, getrennt von Browser/Web-App. Stücke übertragen über ☰ → „Alle Stücke sichern“ und „Datei öffnen“.
- **📄 Noten scannen** (nur Windows-Programm, Menü ⋯): startet das installierte Audiveris unsichtbar im Batch-Modus (`-batch -export`), liest die erzeugte .mxl ein. Audiveris wird gesucht unter `Programme\Audiveris\Audiveris.exe` (auch `bin\Audiveris.bat`); sonst fragt die App nach dem Pfad. Code: `scan_notes` in `src-tauri/src/main.rs`, JS-Block „Noten scannen“ in `index.html`.
