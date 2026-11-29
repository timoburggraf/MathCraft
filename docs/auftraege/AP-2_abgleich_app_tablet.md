# AP-2: Gemeinsamer Lernstand — App-Seite und Tablet-Ansicht (MathCraft)

Scope: nur diese Dateien ändern:
- `/home/timoburggraf/projects/MathCraft/src/app.html` (DIE Quelle)
- `/home/timoburggraf/projects/MathCraft/build/build.py` (nur: Bilder `mot1`–`mot5` mit 1400 px Breite einbetten, `hero`/`win`/`levelup` ebenfalls 1400 px)
- `index.html`/`www/` entstehen durch `build/build.py` — nicht von Hand ändern.
Nicht anfassen: `tutor/` (wird parallel von AP-1 gebaut), `android/`, `dist/`, Git (kein commit/push), keine APK bauen.
Die Bilder `img/raw/mot1.png` … `mot5.png` liegen schon bereit (16:9, 1536×864, ohne Text).

## Pflichtlektüre
- `/home/timoburggraf/projects/MathCraft/docs/fortschritt.md` (Abschnitte „Zielbild“ und „Entscheidungen“ verbindlich)
- `/home/timoburggraf/projects/MathCraft/docs/auftraege/AP-1_abgleich_dienst.md`, Abschnitt **„Vertrag“** — genau diese
  Anfrage/Antwort von `POST /stand` verwenden.
- Vorbild in Vokabel-Quest, `/home/timoburggraf/projects/Elea_Schule/VokabelQuest/src/app.html`:
  - Abschnitt `/* ---- Abgleich` (Funktionen `syncBericht`, `syncUebernehmen`, `syncAbgleich`, `syncKarteHtml`,
    `syncZeitVon`, Versatz-Logik), `ausRoh()` statt `load()`, `gespeichert`-Zähler in `save()`, `freshState().sync`
  - Tablet: CSS-Block `/* ---- Tablet` (vor `</style>`), Konstante `TABLET`, `tabletSeite()`, `naechstesAbzeichen()`,
    `SAETZE`, `motivBild()`, `--tbild` in `render()`, Ergebnisseite mit großem Bild
- MathCraft `src/app.html`: `freshState` (Z. ~545), `load()` (Z. 683), `syncNow()`/`privateRequest()` (Z. ~1122–1360),
  `render()` (Z. 1466), `VIEWS.home` (Z. 2025), `grade()` (Z. 2507), `VIEWS.result` (Z. 3726)

## Leitplanken (wörtlich aus dem Projekt)
- Würfelfuchs: „Der Name ist ein Freitext des Kindes und bleibt strikt lokal — er darf logEvent()/syncNow() nie erreichen (Z1).“
  → `avatar` geht auch nie in `/stand`.
- Private Anfragen nur über `privateRequest()` (signiert, HTTPS). Kein neuer unsignierter Weg.
- Lokal bleiben: avatar, log, wishes, plan, typLog, spassZaehler, server, dev, denkcheck.wunsch.

## Umsetzung
1. Fertigkeiten bekommen `t` (Zeit der letzten Bewertung) — in `grade()` dort setzen, wo `s.d` gesetzt wird; `load` übernimmt `t`.
   Für alte Einträge ohne `t`: `syncZeitVon` = `d − INTERVALS[min(5,l)]·DAY` (wie VQ).
2. `load()` in `load()` + `ausRoh(raw)` teilen (wie VQ), damit die Serverantwort dieselbe Prüfung durchläuft.
3. `S.sync = {versatz:{xp,packs,answers,correct,knobel,check}, heuteTag, heuteVersatz, basis:"", rev, zuletzt, geraete}`;
   `save()` zählt `gespeichert++`.
4. `syncStand()` nach jedem erfolgreichen `syncNow()` (und beim Start nach dem ersten Sync, und beim Zurückkehren in die App),
   nie während einer laufenden Aufgabe/Sitzung; Übernahme nur, wenn sich `gespeichert` seit dem Senden nicht geändert hat,
   sonst Wiederholung nach 5 s. Antwort vor Übernahme auf Vollständigkeit prüfen (skills, units, profile.xp Zahl, stats).
   Fehler 409 „Spielername fehlt“ → in den Einstellungen Hinweis „Trag deinen Namen ein, dann teilen sich deine Geräte den Fortschritt.“
5. Einstellungen: Karte „Gemeinsamer Lernstand“ (zuletzt abgeglichen, Zahl der Geräte, Knopf „Jetzt abgleichen“), wie VQ.
6. Tablet-Ansicht wie VQ (kurze Bildschirmseite ≥ 600 px): breitere Seite (max 1200), größere Schrift, im Querformat
   (≥ 1000 px) zwei Spalten auf der Startseite; rechte Spalte: Bild des Tages (`mot1–5`, täglich wechselnd) mit einem
   deutschen Motivationssatz für einen Achtjährigen (kurz, cool, nicht kindisch, z. B. „Jeder Profi hat mal angefangen.“,
   mindestens 12 Sätze), nächstes Level mit Balken, nächstes Abzeichen mit Fortschritt (aus BADGES), aktuelle Welt mit Bild.
   Beim Üben größere Aufgabenkarten/Knöpfe; Ergebnisseite mit großem Motivationsbild (`object-position:center 28%`).
   Handy-Ansicht bleibt unverändert.

## Lage (gemessen vom Hauptmodell)
- `const KEY = "mathcraft_v1"` (Z. 493), `freshState` ab Z. 545 ohne Feld `sync`; skills-Einträge `{l,d,c,w,h}` ohne `t`.
- `syncNow()` ab Z. 1307 schickt `/sync` per `privateRequest`; es gibt noch kein `/stand` in der App.
- `build/build.py` Z. 41 `WIDE = {"hero", "win", "levelup"}`, Z. 76 Breite 1000/700.
- Git-Stand: sauber bis auf `docs/` und `img/raw/mot*.png` (neu).

## Abnahme
1. **Abnahme** — `cd /home/timoburggraf/projects/MathCraft && .venv/bin/python build/build.py && .venv/bin/python build/smoke_test.py && .venv/bin/python build/logic_test.py && .venv/bin/python build/qa_test.py && .venv/bin/python build/klassen_test.py`
   alle Exit 0, keine JS-Fehler. Dazu Bildschirmfotos (Playwright, `screen` = Viewport) der Startseite 1280×800 und 800×1280,
   einer Aufgabe 1280×800 und der Ergebnisseite 1280×800 sowie der Startseite 412×900 (Handy unverändert) nach
   `/tmp/claude-1000/-home-timoburggraf-projects-E-Mail-Assistent/2503784f-4edb-4911-b883-ee4720fcf288/scratchpad/mc-tab/` — Pfade zurückmelden.

## Rückgabe
Geänderte Dateien, Diff-Zusammenfassung, Testausgaben im Original (letzte Zeile je Test), Pfade der Bildschirmfotos, offene Punkte.

## Stopp
Stoppe sofort und melde zurück, wenn (a) die vorgefundene Lage von „Lage" abweicht, (b) eine Entscheidung nötig ist, die hier nicht vorgegeben ist, oder (c) derselbe Schritt zweimal gescheitert ist — dann mit der Fehlermeldung im Original. Triff keine eigene Architektur-, Stellkanal- oder Scope-Entscheidung.
