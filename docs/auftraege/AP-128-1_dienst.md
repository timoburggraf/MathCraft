# AP 1 (1.28): Dienst – Lernzeit, Missionen, Tablet-Kanal

Scope: Nur ändern: `tutor/abgleich.py`, `tutor/server.py`, `tutor/updates.py`, `tutor/eltern.py`, `build/abgleich_test.py`,
`build/eltern_test.py`, `build/update_test.py`, `build/security_test.py`. NICHT anfassen: `src/`, `android/`, `build/build.py`,
`build/android.sh`, `docs/`, `README.md` (andere arbeiten parallel daran). Projekt: dieses Repo.

Pflichtlektüre: `tutor/abgleich.py` ganz, `tutor/updates.py`, in `tutor/server.py` `version_info`, `/version`, `/app.apk`, `/stand`;
in `tutor/eltern.py` der Seitenaufbau `seite()`. Vorbild (nur lesen): `<Vokabel-Quest>/dienst/server.py`
Zeilen 85–120 (Tablet-Kanal), `zeitkonto()` und `kein_emulator()`.

Leitplanken: Kein commit, kein push, kein Deploy, nichts unter /opt oder /var anfassen, keine Dienste neu starten, nur Test-Verzeichnisse
benutzen. Öffentliches Repo: in neuen Zeilen kein Kindername (Tests: „Alex“), keine Heimnetz-Adresse. Keine neuen
Abhängigkeiten. Deutsche Kommentare mit Umlauten, knapp, im Stil der Datei.

Lage: `aufnehmen(bestand, m, jetzt_ms)` ist reine Datenlogik, `antwort(b, erstmals_hier)` baut die Antwort, je Gerät gibt es
`b["geraete"][gid]` mit `eigen` und `heute`. `version_info()` kennt nur `dist/MathCraft.apk` und `dist/version.json`; dieselben zwei
Dateien liefert `tutor/updates.py`. Bestehende Tests sind grün.

Aufgaben:
1. `/stand`, Eingang (oberste Ebene der Meldung, beide Felder optional, alte Apps schicken sie nicht):
   - `zeit`: `{"JJJJ-MM-TT": Sekunden}` = nur auf diesem Gerät gelernt. Je Gerät und Tag Maximum aus alt und neu, Sekunden 0..86400
     als int, nur gültige Kalendertage (echt parsen) bis morgen, höchstens die letzten 400 Tage behalten. Ablage `geraete[gid]["zeit"]`.
   - `missionen`: `{"JJJJ-MM-TT": Bits}`; Bits & 7, 0 verwerfen; im zentralen Stand per ODER vereinigt, gleiche Tagesprüfung, letzte 800 Tage.
2. Antwort zusätzlich: `missionen` (alle) und `zeitAndere`: `{"JJJJ-MM-TT": Sekunden}` = Summe der ANDEREN Geräte der Gruppe für die letzten
   drei Tage, die darin vorkommen. `antwort()` braucht dafür die Gerätekennung. Alte Bestände ohne diese Felder müssen weiter funktionieren.
3. Reine Funktion `zeitkonto(bestand, tag)` in `abgleich.py`: Konstanten `KONTO = {"block": 15, "bonus": 30, "deckel": 60}`; gelernte
   Minuten = abgerundete Summe aller Geräte / 60; verdient = min(deckel, (min // block) * bonus). Rückgabe
   `{"tag", "min", "verdient", "fehlt", "voll", "geraete": n}`; `fehlt` = Minuten bis zur nächsten Gutschrift (0, wenn voll).
4. Elternseite: neuer Abschnitt „Zeitkonto“ weit oben, je Spielstand unter `<home>/stand/*.json`: heute gelernte Minuten, verdiente
   Zusatzminuten, dazu die letzten 7 Tage als kleine Tabelle (Tag, gelernt, verdient) und der Satz „Freigeben in Family Link“.
   Kurz erklären: 15 Minuten Lernen = 30 Minuten frei, höchstens 60 am Tag, Stand der letzten Meldung mit Uhrzeit.
   Der Bestand enthält keinen Namen (Dateiname ist ein Hash): Namen über vorhandene Gerätenamen (`SP.geraetestand()`) zur Kennung
   auflösen, sonst „Spielstand“. Nur Gerätenamen verwenden, die in `geraete` des Bestands vorkommen. Alles escapen. Ohne Daten: ein ruhiger Satz.
   Ein unlesbarer Bestand darf die Seite nicht umwerfen. Kein Skript (CSP).
5. Tablet-Kanal in `server.py` UND `updates.py`: `/version?geraet=tablet` und `/app.apk?geraet=tablet` liefern
   `dist/version-tablet.json` / `dist/MathCraft-Tablet.apk` (Feld `apk` dann `/app.apk?geraet=tablet`, Downloadname `MathCraft-Tablet.apk`). Jeder andere Wert
   und kein Wert = Handy wie bisher. Fehlt die Tablet-Datei: 404, nie die Handy-APK.
6. `POST /stand` und `POST /sync` von Emulatoren abweisen (403), erkannt am User-Agent wie im Vorbild. Muss VOR dem Schreiben greifen.
7. Tests ergänzen (abgleich, eltern, update, security): Maximum je Tag, zwei Geräte zählen zusammen und nie das eigene doppelt,
   kaputte Werte (inf, negativ, Text, „2026-13-40“, Zukunft), ODER der Missionen, alte Meldung ohne Felder, Konto an den Grenzen
   14:59 / 15:00 / 30:00 / 90:00 Minuten, Tablet-Kanal samt 404, Emulator abgewiesen, Elternseite zeigt dieselben Minuten.

Abnahme: `for t in abgleich security eltern update sync; do .venv/bin/python build/${t}_test.py | tail -3; done`
– alle grün. Rot-Beleg: die neuen Prüfungen in `abgleich_test.py` einmal gegen den alten Code laufen lassen (z. B. `git stash` NUR für
`tutor/abgleich.py` vermeiden; stattdessen `git show HEAD:tutor/abgleich.py` in einen Temp-Ordner und dort testen) und die rote Ausgabe mitliefern.
Hinweis: `update_test`/`sync_test` brauchen eine gebaute `index.html`; sie liegt vor. NICHT selbst bauen.

Rückgabe: geänderte Dateien, kurze Diff-Zusammenfassung, Testausgaben im Original, offene Punkte. Keine Erzählung.

Stopp-Regeln: Stoppe sofort und melde zurück, wenn (a) die vorgefundene Lage von „Lage“ abweicht, (b) eine Entscheidung nötig ist, die hier
nicht vorgegeben ist, oder (c) derselbe Schritt zweimal gescheitert ist – dann mit der Fehlermeldung im Original. Triff keine eigene
Architektur-, Stellkanal- oder Scope-Entscheidung.
