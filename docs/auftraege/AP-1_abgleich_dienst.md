# AP-1: Gemeinsamer Lernstand — Dienstseite (MathCraft)

Scope: nur diese Dateien anlegen/ändern:
- NEU `/home/timoburggraf/projects/MathCraft/tutor/abgleich.py` (reine Datenlogik, ohne Flask)
- `/home/timoburggraf/projects/MathCraft/tutor/server.py`: neue Route `POST /stand`, sonst nichts
- `/home/timoburggraf/projects/MathCraft/tutor/security.py`: nur `DEVICE_ROUTES` um `"/stand"` ergänzen
- NEU `/home/timoburggraf/projects/MathCraft/build/abgleich_test.py`
- `/home/timoburggraf/projects/MathCraft/build/security_test.py`: Prüfungen für /stand ergänzen (unsigniert → abgelehnt, fremdes `dev` → 403)
Nicht anfassen: `src/app.html`, `index.html`, alles unter `android/`, `dist/`, `/opt`, `/var/lib`, Dienste (kein systemctl), Git (kein commit/push).

## Pflichtlektüre
- `/home/timoburggraf/projects/MathCraft/docs/fortschritt.md` (Abschnitt „Entscheidungen“ ist verbindlich)
- Vorbild, fast 1:1 zu übertragen: `/home/timoburggraf/projects/Elea_Schule/VokabelQuest/dienst/abgleich.py` und
  `/home/timoburggraf/projects/Elea_Schule/VokabelQuest/build/abgleich_test.py` (57 Prüfungen, inkl. der Härtungen
  gegen inf, Zukunftszeiten, Erstabgleich „höhere Stufe gewinnt“)
- `/home/timoburggraf/projects/MathCraft/tutor/server.py` Route `/sync` (Z. 167–222: Signaturprüfung über `g.device`,
  `MAX_BODY`, Fehlerantworten) und `tutor/speicher.py` (`kopf`, `ignorierte`, `saeubere_name`, Ablage unter `MC_STATE_HOME`)
- `/home/timoburggraf/projects/MathCraft/tutor/security.py` (DEVICE_ROUTES, authorize)
- `/home/timoburggraf/projects/MathCraft/build/security_test.py` (wie dort Dienst und Schlüssel im Test aufgesetzt werden)

## Leitplanken (aus Projektregeln, wörtlich)
- „Private Dienst-Daten liegen unter /var/lib/mathcraft/state außerhalb des Projekts“ — im Code nur über
  `MC_STATE_HOME` (wie speicher.py), nie Pfade ins Projekt.
- Der Würfelfuchs-Name (`avatar`) „bleibt strikt lokal — er darf logEvent()/syncNow() nie erreichen (Z1)“: /stand
  nimmt kein avatar-Feld an und gibt keins zurück.
- „Geräte dürfen nur ihren eigenen Lernstand liefern“: `dev` im Rumpf muss `g.device["dev"]` sein, sonst 403.
- Keine Secrets in Code, Tests oder Ausgaben.

## Vertrag (verbindlich, die App wird parallel danach gebaut)
Anfrage `POST /stand` (signiert wie /sync, Text-JSON), Rumpf:
```
{v:1, dev, name, fassung:{code,name}, erst:bool, einstGeaendert:bool,
 eigen:{xp,packs,answers,correct,knobel,check}, heute:{tag,n},
 stand:{skills:{<id>:{l,d,c,w,h,t}}, units:{<id>:{stars,plays,sofort,pausiertBis,rev}},
        badges:[...], lastUnitId, aktiv, lastDay, streak, bestStreak, bestCombo,
        checkBoden:{<disziplin>:<stufe>}, denkcheck:{laeufe:[...], benutzt:[...]}, wishesDone:[...],
        einst:{settings:{...}, goal, klasse, einstieg}}}
```
Antwort 200:
```
{ok:true, rev, geraete, skills, units, einst, denkcheck:{laeufe, benutzt}, wishesDone,
 profile:{xp, badges, lastUnitId, lastDay, streak, bestStreak, todayDay, todayCount, checkBoden},
 stats:{packs, answers, correct, knobel, check, bestCombo}}
```
Fehler: 400 kaputte Meldung (nie 500 — auch TypeError/OverflowError abfangen), 403 fremdes dev,
409 `{error:"Spielername fehlt"}` ohne Namen, 409 `{error:"nicht mitgezählt"}` für auf der Elternseite ausgeblendete Geräte, 413 zu groß.

## Regeln (wie fortschritt.md „Entscheidungen“)
- Gruppe = `saeubere_name(name)`, getrimmt, casefold; Datei `MC_STATE_HOME/stand/<sha256(gruppe)>.json`, atomar schreiben
  (tmp + replace), unter Lock; Erstmeldung jedes Geräts unverändert nach `MC_STATE_HOME/stand-sicherung/` (höchstens 30),
  Bestand einmal am Tag sichern. Rechte wie speicher.py (Dateien 0600, Verzeichnisse 0700).
- skills: `_juenger` (t, dann l), beim ersten Abgleich (`erst`) `_hoeher` (l, dann t); `h` vom Sieger (nur 0/1, höchstens 12),
  c/w Maximum. units: stars (≤3), plays, sofort Maximum, pausiertBis Maximum aber ≤ jetzt+30 Tage, rev vom Eintrag mit mehr plays.
- Zähler eigen je Gerät monoton (max), Summe über Geräte der Gruppe; bestCombo Maximum der gemeldeten Werte.
- heute: wie VQ. Serie aus Lerntagen (lastDay/streak-Läufe), bestStreak max. badges vereinigt. checkBoden je Disziplin Maximum
  (Stufe 1..8). lastUnitId vom Gerät mit größtem `aktiv`, Erstgerät ohne mehr Gelerntes verschiebt ihn nicht.
- einst: wie VQ (geändert gewinnt; Erstgerät nur, wenn es mehr Fertigkeiten hat; Größe < 4000 Zeichen JSON).
- denkcheck.laeufe: Vereinigung nach `start` (gleiches start = derselbe Lauf, der mit größerem `fertig` gewinnt), sortiert, höchstens 10;
  benutzt: Vereinigung, höchstens 600 Strings ≤ 40 Zeichen. wishesDone: Vereinigung nach (ziel,id,t), höchstens 200 Objekte.
- Härtung: nur endliche Zahlen (`math.isfinite`), Zeiten ≤ jetzt, Tage ≤ heute+1 (heute = jetzt_ms // 86400000).

## Lage (gemessen vom Hauptmodell)
- `tutor/security.py:25` `DEVICE_ROUTES = {"/sync", "/erklaer", "/pair"}`.
- `/sync` liegt in `tutor/server.py` ab Z. 167; Antwort dort `jsonify(ok=True, ack=..., ...)`.
- Es gibt noch keine Datei `tutor/abgleich.py` und kein `build/abgleich_test.py`.
- Tests laufen mit `.venv/bin/python` im Projektordner; `build/security_test.py` existiert und ist grün.

## Abnahme
1. **Abnahme** — `cd /home/timoburggraf/projects/MathCraft && .venv/bin/python build/abgleich_test.py && .venv/bin/python build/security_test.py`
   beide Exit 0. abgleich_test enthält mindestens die Fälle aus dem VQ-Vorbild (übertragen) plus: Gruppen getrennt
   (Gerät „Erik“ sieht nichts von „Tester“), ohne Namen → Fehler, h/pausiertBis/denkcheck/checkBoden-Regeln.
   Rot-Beleg: zeige per Mutation in einer Kopie (z. B. `_hoeher` → `_juenger`, `isfinite` entfernt), dass Prüfungen anschlagen.

## Rückgabe
Geänderte/neue Dateien, kurze Diff-Zusammenfassung, Ausgaben beider Tests im Original (letzte Zeilen), Mutationsergebnis, offene Punkte.

## Stopp
Stoppe sofort und melde zurück, wenn (a) die vorgefundene Lage von „Lage" abweicht, (b) eine Entscheidung nötig ist, die hier nicht vorgegeben ist, oder (c) derselbe Schritt zweimal gescheitert ist — dann mit der Fehlermeldung im Original. Triff keine eigene Architektur-, Stellkanal- oder Scope-Entscheidung.
