# Fortschritt: Gemeinsamer Lernstand Handy ↔ Tablet und Tablet-Ansicht (Fassung 1.27)

Vorbild: Vokabel-Quest 1.19 (`~/projects/Elea_Schule/VokabelQuest/dienst/abgleich.py`, README Abschnitt
„Gemeinsamer Lernstand“) — dort am 29.11.2026 gebaut, gegengeprüft (4 Blocker behoben) und ausgerollt.
Stand: 2026-11-29, fortgeschrieben vom Hauptmodell

## Zielbild

Mit Timo vereinbart am 2026-11-29 („Das Zielbild ist auch in Ordnung für die Mathe“, analog Vokabel-Quest).

Ergebnis: MathCraft 1.27 auf Eriks Tablet (Redmi Pad, 192.168.0.96); Eriks Lernstand wird zwischen seinem bisherigen
Gerät (Kennung 94775add…, Spielername „Erik“) und dem Tablet über den sicheren Heim-Dienst (:8792) zusammengeführt;
eigene, größere Tablet-Ansicht mit motivierenden Bildern.
Fertig, wenn:
- `build/abgleich_test.py` grün, inkl. erster Abgleich in beiden Reihenfolgen und Lernen ohne WLAN auf beiden Geräten;
- Zwei-Geräte-Test gegen den echten Dienst (`build/sync_test.py` erweitert) grün; alle übrigen Tests grün (security_test!);
- Foto vom Tablet zeigt Eriks Stand vom bisherigen Gerät (XP, Sterne, Serie);
- eine auf dem Tablet gelöste Aufgabe ist danach auf dem anderen Gerät sichtbar.
Nicht-Ziele: Tutor-/Planlogik, Elternseite (außer Anzeige des Abgleichs), Würfelfuchs-Name (bleibt strikt lokal, Z1).
Freigabepunkte: Ausrollen nach /opt/mathcraft (root) führt Timo per `sudo`-Befehl aus der Zwischenablage aus.

## Entscheidungen (Hauptmodell)

- **Wer teilt sich einen Stand:** nur gekoppelte Geräte (Gerätesignatur wie /sync) mit **demselben Spielernamen**
  (`profile.name`, getrimmt, Groß/Klein egal). Ohne Namen kein Abgleich (App zeigt Hinweis). Auf der Elternseite
  „nicht mitzählen“-Geräte nehmen nicht teil. Ablage `MC_STATE_HOME/stand/<sha256(name)>.json`.
- **Regeln** wie Vokabel-Quest: Fertigkeiten (skills) mit Zeitstempel `t` (neu, beim Bewerten gesetzt; alt aus
  `d − INTERVALS[l]` zurückgerechnet) → jüngste Übung gewinnt, beim ersten Abgleich eines Geräts die höhere Stufe;
  `h` vom Sieger, `c`/`w` Maximum. units: stars/plays max, pausiertBis/sofort max (pausiertBis ≤ jetzt+30 Tage),
  rev vom Eintrag mit mehr plays. XP und stats packs/answers/correct/knobel/check als Eigenanteil je Gerät, summiert;
  bestCombo max. Tagesziel Summe am selben Tag. Serie aus Lerntagen. Abzeichen vereinigt. checkBoden je Disziplin max.
  Einstellungen (settings, goal, klasse, einstieg) zuletzt geändert gewinnt (Basis-Vergleich), Erstgerät nur mit
  mehr Gelerntem. denkcheck.laeufe vereinigt (nach start), benutzt vereinigt. wishesDone vereinigt.
- **Lokal bleiben:** avatar (Würfelfuchs, Z1), log, wishes, plan, typLog, spassZaehler, server, dev, denkcheck.wunsch.
- **Härtung** wie VQ-Gegenprüfung: nur endliche Zahlen, Zeiten ≤ jetzt, Tage ≤ heute+1, Antwort der App vor
  Übernahme vollständig prüfen, kaputte Meldung → 400, nie 500.

## Arbeitspakete

| AP | Inhalt | Wer | Abnahmebefehl | Status | Nachweis |
|---|---|---|---|---|---|
| 1 | `tutor/abgleich.py` + Route `POST /stand` (DEVICE_ROUTES) + `build/abgleich_test.py` | umsetzer | `.venv/bin/python build/abgleich_test.py && .venv/bin/python build/security_test.py` | abgenommen | 98/98 + security 19 OK; Mutationen rot (29.11.); avatar aus Erstmeldungs-Sicherung entfernt |
| 2 | App: Zeitstempel je Fertigkeit, `syncStand()` nach `/sync`, Übernahme mit Versatz; Tablet-Ansicht | umsetzer | `build/build.py`, `smoke_test`, `logic_test`, `sync_test` grün | abgenommen | smoke ok, logic 292, qa 43, klassen 42; Fotos gesichtet; `build/geraete_test.py` 22/22 gegen echten HTTPS-Dienst, Mutation `_hoeher`→`_juenger` rot |
| 3 | 5 Motivationsbilder (OpenRouter, Stil `build/make_images.py`) | Hauptmodell | Übersichtsbogen gesichtet | abgenommen | `img/raw/mot1-5.png`, 0,20 $ |
| 4 | Gegenprüfung | pruefer | BLOCKER = 0 nach Nacharbeit | offen | |
| 5 | Release 1.27, Ausrollen (Timo sudo), Tablet koppeln + installieren, Nachweis | Hauptmodell | Foto + Elternseite | offen | |

## Ergebnis 29.11.2026, 12:13

Dienst ausgerollt (`/opt/mathcraft/releases/v3-20261129`, Rückweg im Ausrollskript), 1.27 auf Eriks Handy (94775add) und
Tablet (03676d8c, neu gekoppelt). Beide zeigen denselben Stand (Fotos: Level 10, 39 Sterne, 7/16 Abzeichen, 7 gemeistert,
Weiterspielen Weltraum Stufe 4). Gegenprüfung AP-4: 2 Blocker (Denk-Check-Zwischenstand, Sterne vs. Paketfassung) behoben.
Offen (Entscheidung Timo): „Alles löschen“ wirkt nur lokal; Gruppe hängt am Spielernamen.

## Erkenntnisse
- Nach dem Koppeln gleicht das Tablet erst nach „Jetzt übertragen“ bzw. dem nächsten Takt ab; „Jetzt abgleichen“ direkt nach der Kopplung blieb ohne Wirkung (nicht weiter untersucht).

- Flask sortiert JSON-Schlüssel: „erste Fertigkeit“ im Test war keine der doppelt geübten → Test prüfte nichts (Mutation blieb grün). Gezielte IDs prüfen.
- Eriks Handy: Redmi Note 10 Pro, 192.168.0.79:5555 (adb gekoppelt 29.11.), MathCraft 1.26.

- Xiaomi-Kindersicherung blockierte adb-Installationen (Muster) — am 29.11. auf beiden Tablets aus.
- API-Kanal (Aktionsguthaben) bis 01.12.2026 00:00 UTC gesperrt (Ausgabenlimit) → Subagenten über das Abo.
