# AP-4: Gegenprüfung „Gemeinsamer Lernstand“ MathCraft 1.27 (nur lesen, Tests ausführen erlaubt)

Prüfe unabhängig, ob der neue Abgleich Eriks echten Lernstand gefährden kann. Ändere nichts.

## Gegenstand (uncommittete Änderungen, `git -C /home/timoburggraf/projects/MathCraft diff` + neue Dateien)
- `tutor/abgleich.py` (neu), `tutor/server.py` (Route `POST /stand`), `tutor/security.py` (DEVICE_ROUTES)
- `src/app.html`: Abschnitt „Abgleich“ (`syncBericht`, `syncUebernehmen`, `syncStand`), `ausRoh()`, `t` in `grade()`, Tablet-Teil
- Tests: `build/abgleich_test.py` (neu), `build/security_test.py`

## Anforderungen
1. Kein Lernstand geht verloren: Sterne, Stufen gemeisterter Fertigkeiten, XP, Serie, Abzeichen, Denk-Check-Böden — auch wenn
   beide Geräte ohne WLAN gelernt haben, in beiden Reihenfolgen des ersten Abgleichs, und wenn eine Antwort verloren geht.
2. XP/Zähler werden nie doppelt gezählt (Versatz-Logik App + Eigenanteil je Gerät im Dienst).
3. Sicherheit: `/stand` nur signiert, nur eigenes `dev`, keine Daten einer anderen Spielergruppe (Name) erreichbar,
   kaputte/feindliche Meldungen (inf, NaN, Zukunftszeiten, Riesenobjekte, falsche Typen) → 400, nie 500, nie dauerhaft kaputter Bestand.
4. Würfelfuchs-Name (`S.avatar`) verlässt das Gerät nie (Projektregel Z1) — auch nicht in Sicherungen.
5. Bekannte Fallen aus der Vorbild-Gegenprüfung (Vokabel-Quest 29.11.): Zukunftswerte, inf, Erstabgleich verliert Meisterung,
   Tageswechsel-Abzüge beim Start vor dem Abgleich, unvollständige Serverantwort leert den lokalen Stand.
6. Speziell prüfen: `pruefeRevisionen()` (setzt Sterne bei geänderter Paketfassung zurück) im Zusammenspiel mit dem Abgleich;
   „Alles löschen“ + Erstabgleich.

## Erlaubt auszuführen
`cd /home/timoburggraf/projects/MathCraft && .venv/bin/python build/abgleich_test.py`, `.venv/bin/python build/security_test.py`,
Nachstellungen im Speicher (Python-Import von `tutor/abgleich.py`, keine Dateien außerhalb von /tmp schreiben).
Nicht: Dienste, /var/lib, /opt, Git-Schreibbefehle, Geräte.

## Format
BLOCKER: Datei:Zeile — Szenario — Beleg
HINWEIS: Datei:Zeile — …
GEPRÜFT: was gelesen/ausgeführt
FAZIT: ein Absatz
