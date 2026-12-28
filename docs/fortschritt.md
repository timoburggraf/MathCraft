# Fortschritt: Eigene Tablet-App, Mission, Monats-Saison und Zeitkonto (Fassung 1.28)

Vorbild: Vokabel-Quest 1.20 (`src/tablet.js`, `src/tablet.css`, `StiftPlugin.java`, Commit d1af58d dort).
Entwürfe: `entwurf/tablet/` (4 Bilder). Vorgänger: `docs/archiv/fortschritt-1.27.md`.
Stand: 2026-12-28, fortgeschrieben vom Hauptmodell

## Zielbild

Von Timo bestätigt am 2026-12-28 („Ja, die Entwürfe sehen toll aus“; Stift vorhanden, baugleich zum Vorbild-Tablet).

Fertig, wenn:
- die eigene Tablet-App auf dem Tablet des Kindes läuft und der Lernstand erhalten ist;
- Startseite und alle Aufgaben im Querformat ohne Scrollen passen;
- Zahlen mit dem Stift gehen und falsche nicht als richtig zählen;
- das Zeitkonto auf Tablet und Elternseite dieselben Minuten zeigt;
- die Handy-App weiter läuft und alle Tests grün sind.
Nicht-Ziele: Tutor-/Planlogik, neue Aufgabenpakete, automatisches Freischalten in Family Link.
Freigabepunkte: Ausrollen nach /opt/mathcraft per `sudo` durch Timo (ein Befehl, Zwischenablage).

## Entscheidungen (Hauptmodell)

- **Zwei Apps aus einem Kern:** Flavors `handy`/`tablet`, gleiche Kennung und Signatur (Update behält Lernstand und
  Kopplung). `BUILD.geraet` wird beim Bauen gesetzt. Update-Kanal `?geraet=tablet`, Dateien `dist/MathCraft-Tablet.apk`
  und `dist/version-tablet.json`. Alte 1.27 auf dem Tablet fragt ohne Zusatz und bekäme die Handy-App: Tablet per adb.
- **Zeitkonto:** 15 min Lernen = 30 min frei, höchstens 60 min extra am Tag. Gezählt wird, wenn eine Aufgabe offen und
  die App sichtbar ist und die letzte Berührung ≤ 2 min her ist. Handy und Tablet zusammen. Konstanten in App und Dienst.
- **Transport über `/stand`** (signiert, kein neuer Zugang): `zeit` = eigene Sekunden je Tag und Gerät (Maximum je Tag),
  Antwort `zeitAndere` = Sekunden der übrigen Geräte. `missionen` = Bits je Tag, vereinigt (ODER).
- **Mission:** 1 Aufwärmen (Wiederholen), 2 Neues Paket, 4 Du wählst. Alle drei = ein Fundstück der Monats-Saison.
- **Stift:** Aufgabe links, Karoblatt zum Ausprobieren (wird nie gelesen) und Antwortfeld rechts. Zwei Erkenner; weichen
  sie voneinander ab, wird um eine deutlichere Zahl gebeten. Das Urteil „unsicher“ hängt nie von der Lösung ab.
- **Probefassung** (`MC_PROBE=1`) spricht nie mit dem Heim-Dienst; Emulatoren dürfen nichts melden.
- Öffentliches Repo: kein Kindername, keine Heimnetz-Adresse in neuen Zeilen; in Tests heißt das Kind „Alex“.

## Arbeitspakete

| AP | Inhalt | Wer | Abnahmebefehl | Status | Nachweis |
|---|---|---|---|---|---|
| 1 | Dienst: `zeit`/`missionen` im Abgleich, Tablet-Kanal, Zeitkonto auf der Elternseite | umsetzer | `abgleich_test`, `security_test`, `eltern_test`, `update_test` | abgenommen | abgleich 129, eltern 111, update 32, sync 49, security OK; neue Prüfungen rot gegen alten Code |
| 2 | Bau: Flavors, `StiftPlugin`, `build.py`/`android.sh` | umsetzer | beide APKs in Probeordner | abgenommen | beide Debug-APKs; libdigitalink nur im Tablet, Querformat im Manifest |
| 3 | App-Kern: Mission, Saison, Zeitkonto, Lernzeit | Hauptmodell | `logic_test`, `qa_test`, `klassen_test` | abgenommen | logic 292, qa 43, klassen 42, smoke 121 Pakete, geraete 22 |
| 4 | Tablet-Oberfläche `src/tablet.js`, `src/tablet.css` + `build/tablet_test.py` | Hauptmodell | `tablet_test` | abgenommen | 86/86: 856 Pakete-Aufgaben und Denk-Check, 1280×752 und 1180×700, Fotos gesichtet |
| 5 | Gegenprüfung | pruefer | BLOCKER = 0 nach Nacharbeit | abgenommen | 2 Blocker (Wertung vor dem Sehen, Handballen vor dem Stift) und 8 Hinweise behoben; neue Prüfungen gegen alten Stand rot, neu 103/103 |
| 6 | Release 1.28, Ausrollen, Nachweis am Tablet | Hauptmodell + Timo | Foto, Elternseite | teilweise | 1.29 seit 28.12.2026, 10:28 im Dienst und auf dem Tablet (Foto: Stand vollständig, Stift bereit, Abgleich 10:29 mit 2 Geräten); offen: Minuten Tablet gegen Elternseite, Handschrift des Kindes, Handy auf 1.29 |

## Nachtrag 1.29: Spielstände der Kinder trennen (Auftrag Timo, 28.12.2026)

Fehler (nachgestellt): Ein Gerät mit fremdem Fortschritt, umbenannt auf den Namen eines anderen Kindes, schrieb seinen Stand
in dessen Konto. Fertig, wenn: `build/kinder_test.py` grün (Handy und Tablet, echter Dienst), Gegenprüfung ohne Blocker,
1.29 ausgerollt und auf dem Tablet. Entscheidungen: Bindung Gerät → Kind steht im Bestand selbst (`geraete`), keine eigene
Datei; je Kind auf einem Gerät eine eigene Kennung, weil Auswertung und Kopplung daran hängen (Tutorplan und Elternwünsche sind noch für alle gemeinsam); Wechsel mit
Neuladen der Seite; im Zweifel getrennt statt vermischt.
1.28 lief am 28.12. auf dem Tablet, Lernstand vollständig (Foto: Level 10, 39 Sterne, 7 gemeistert).

Stand 1.29: gebaut und getestet (kinder 68, abgleich 133, geraete 24, security, smoke 121 Pakete, tablet 103). Gegenprüfung in
zwei Runden: vier Blocker behoben (alter Name nach Umbenennen, veraltete Ablage, zweites Fenster speichert bzw. wechselt).
Ausgerollt am 28.12.2026, 10:28 (`/opt/mathcraft/releases/v3-20261228b`, Rückweg `v3-20261129`).

## Nächste Fassung 1.30 (Zielbild vorgeschlagen, Bestätigung durch Timo steht aus)

Von Timo am 28.12.2026 entschieden: Tutorplan und Elternwünsche je Kind trennen; 1 Minute Lernen = 1 Minute Bildschirmzeit,
sparen und einlösen, Menge frei wählbar; Lernzeit zählt nur mit echten Antworten.
Vorgeschlagen: Die Uhr läuft nach einer Antwort höchstens 4 Minuten weiter; schnell geratene falsche verlängern sie nicht.
Konto, Einlösen und Tagesgrenze führt ein eigener Dienst einer anderen Sitzung (127.0.0.1:8798): MathCraft meldet Sekunden je
Tag und zeigt den Stand; Zuordnung Kind → Schlüssel außerhalb des Repos; ohne den Dienst nur die eigenen Minuten.
Offen: Tagesgrenze (keine oder 120 Minuten), sofortige Freigabe.

## Erkenntnisse
- `qa_test` und `gef_animation_test` messen dicht an Animationszeiten und kippen unter Volllast: nicht neben `smoke_test` starten.
- Feste Testports (8796–8799) stießen mit anderen Diensten auf dem Rechner zusammen → `testhilfe.freier_port()`.
- `smoke_test` lief in 280 s nicht durch → auf sechs Prozesse verteilt, weiter alle 121 Pakete, rund 73 s.
- Hängt der Rechner am Kabel, erkennt `build.py` die Kabel-Adresse; der Dienst lauscht auf der WLAN-Adresse.
  Beim Release `MC_SERVER` ausdrücklich setzen.
- Echte Schrifterkennung im Emulator (`build/android_test.py`, Probefassung): 32 von 32 synthetischen Zahlen sicher und
  richtig gelesen, 13 und 41 zählen nicht als 14. Die Schrift des Kindes ist damit noch nicht belegt.
- Kinder setzen mitten in der Zahl ab: Nachgefragt wird erst nach 1,5 s ohne neuen Strich, sonst löschte die Nachfrage
  eine halbe 4.
- Offen (Entscheidung Timo): Das Zeitkonto zählt auch ohne Antwort, wenn alle zwei Minuten jemand tippt.
