# -*- coding: utf-8 -*-
"""Prüfungen für den gemeinsamen Lernstand (tutor/abgleich.py).

    .venv/bin/python build/abgleich_test.py

Spielt durch, was zwischen Handy und Tablet passieren kann: erster Abgleich in
beiden Reihenfolgen, Lernen ohne WLAN auf beiden Geräten, doppelt gesendete
oder verlorene Antworten, Serie, Tagesziel, Einstellungen, Härtung gegen
unendliche Zahlen und Zukunftszeiten, Ablage und Gruppentrennung."""
import json as _json
import os
import stat
import sys
import tempfile
import datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tutor"))
import abgleich  # noqa: E402

FEHLER = []
N = 0


def pruefe(bed, text):
    global N
    N += 1
    if not bed:
        FEHLER.append(text)
        print("  ✗", text)


HANDY, TABLET, TABLET2 = "a1" * 8, "b2" * 8, "c3" * 8


def meldung(gid, skills=None, eigen=None, erst=False, geaendert=False, einst=None, name="Erik", **stand):
    e = {k: 0 for k in abgleich.ZAEHLER}
    e.update(eigen or {})
    s = {"skills": skills or {}, "units": {}, "badges": [], "lastUnitId": "", "aktiv": 0,
         "lastDay": 0, "streak": 0, "bestStreak": 0, "bestCombo": 0, "checkBoden": {},
         "denkcheck": {"laeufe": [], "benutzt": []}, "wishesDone": [],
         "einst": einst if einst is not None else {"settings": {"sound": True}, "goal": 15, "klasse": 5, "einstieg": 2}}
    heute = stand.pop("heute", {"tag": 0, "n": 0})
    s.update(stand)
    return {"v": 1, "dev": gid, "name": name, "fassung": {"code": 127, "name": "1.27"}, "erst": erst,
            "einstGeaendert": geaendert, "eigen": e, "heute": heute, "stand": s}


JETZT = 1000 * abgleich.TAG_MS          # "heute" ist Tag 1000; die Tage im Test liegen davor


def fk(l, t, c=1, w=0, d=0, h=None):
    return {"l": l, "d": d, "c": c, "w": w, "h": h if h is not None else [], "t": t}


def lauf(bestand, *meldungen):
    a = None
    for m in meldungen:
        bestand, a = abgleich.aufnehmen(bestand, m, JETZT)
    return bestand, a


def kaputt(m):
    try:
        abgleich.aufnehmen(None, m, JETZT)
        return False
    except ValueError:
        return True


print("1 Handy mit Lernstand zuerst, danach das neue Tablet")
handy = meldung(HANDY, {"a": fk(5, 100), "b": fk(3, 90)}, {"xp": 1200, "answers": 400},
                erst=True, einst={"settings": {"sound": True}, "goal": 25, "klasse": 5, "einstieg": 2},
                units={"u1": {"stars": 3, "plays": 4, "sofort": 0, "pausiertBis": 0, "rev": "r1"}},
                badges=["first", "five"], lastDay=500, streak=6, bestStreak=9, lastUnitId="u1", aktiv=100,
                bestCombo=14)
tablet = meldung(TABLET, erst=True, einst={"settings": {"sound": False}, "goal": 15, "klasse": 5, "einstieg": 2})
b, a = lauf(None, handy, tablet)
pruefe(a["profile"]["xp"] == 1200, f"XP vom Handy auf dem Tablet: {a['profile']['xp']}")
pruefe(a["skills"]["a"]["l"] == 5 and a["skills"]["b"]["l"] == 3, "Fertigkeitsstufen übernommen")
pruefe(a["units"]["u1"]["stars"] == 3, "Sterne übernommen")
pruefe(a["einst"]["goal"] == 25, f"Tagesziel des Handys bleibt (nicht die Vorgabe des Tablets): {a['einst']}")
pruefe(a["profile"]["streak"] == 6 and a["profile"]["bestStreak"] == 9, f"Serie: {a['profile']}")
pruefe(a["profile"]["lastUnitId"] == "u1", "Weiterlernen zeigt auf die Einheit vom Handy")
pruefe(a["geraete"] == 2, "zwei Geräte bekannt")
pruefe(a["stats"]["bestCombo"] == 14, f"bestCombo: {a['stats']}")

print("2 Umgekehrte Reihenfolge: leeres Tablet zuerst, dann das Handy")
b2, a2 = lauf(None, tablet, handy)
pruefe(a2["einst"]["goal"] == 25, f"Handy-Einstellungen gewinnen, weil es mehr gelernt hat: {a2['einst']}")
pruefe(a2["profile"]["xp"] == 1200, "XP stimmen auch in dieser Reihenfolge")

print("3 Beide lernen ohne WLAN, dann Abgleich")
h2 = meldung(HANDY, {"a": fk(5, 200, c=3), "b": fk(3, 90), "c": fk(2, 210)},
             {"xp": 1300, "answers": 430}, lastDay=501, streak=7, bestStreak=9)
t2 = meldung(TABLET, {"a": fk(4, 300, c=2, w=1, h=[1, 0]), "b": fk(4, 310)},
             {"xp": 80, "answers": 25}, lastDay=501, streak=7, bestStreak=9)
b3, a3 = lauf(b, h2, t2)
pruefe(a3["skills"]["a"]["l"] == 4 and a3["skills"]["a"]["t"] == 300, "a: die jüngere Übung (Tablet) gilt")
pruefe(a3["skills"]["a"]["c"] == 3 and a3["skills"]["a"]["w"] == 1, "a: Zähler richtig/falsch je größter Wert")
pruefe(a3["skills"]["a"]["h"] == [1, 0], f"a: h vom Sieger: {a3['skills']['a']['h']}")
pruefe(a3["skills"]["b"]["l"] == 4, "b: Tablet-Fortschritt kommt an")
pruefe(a3["skills"]["c"]["l"] == 2, "c: nur auf dem Handy geübt, bleibt erhalten")
pruefe(a3["profile"]["xp"] == 1380, f"XP addiert 1300 + 80: {a3['profile']['xp']}")
pruefe(a3["stats"]["answers"] == 455, f"Antworten addiert: {a3['stats']['answers']}")
pruefe(a3["profile"]["streak"] == 7, f"gleicher Lerntag zählt einmal: {a3['profile']['streak']}")

print("4 Dieselbe Meldung zweimal (Antwort ging verloren)")
b4, a4 = lauf(b3, t2, t2, h2)
pruefe(a4["profile"]["xp"] == 1380, f"nichts doppelt gezählt: {a4['profile']['xp']}")
pruefe(b4["rev"] == b3["rev"] + 3, "jede Meldung zählt als Abgleich")

print("5 Ein älterer Stand kommt verspätet an")
alt = meldung(TABLET, {"a": fk(2, 250), "b": fk(1, 100)}, {"xp": 40})
b5, a5 = lauf(b3, alt)
pruefe(a5["skills"]["a"]["l"] == 4 and a5["skills"]["b"]["l"] == 4, "alter Stand überschreibt nichts")
pruefe(a5["profile"]["xp"] == 1380, "Eigenzähler fallen nicht zurück")

print("6 Serie über zwei Geräte")
h6 = meldung(HANDY, lastDay=600, streak=3, bestStreak=3)
t6 = meldung(TABLET, lastDay=602, streak=1, bestStreak=1)
_, a6 = lauf(None, h6, t6)
pruefe(a6["profile"]["streak"] == 1, f"Lücke am Tag 601: Serie 1 ({a6['profile']['streak']})")
_, a6b = lauf(None, h6, meldung(TABLET, lastDay=603, streak=2, bestStreak=2))
pruefe(a6b["profile"]["streak"] == 2 and a6b["profile"]["lastDay"] == 603,
       f"602–603 auf dem Tablet, 598–600 auf dem Handy: Serie 2 ({a6b['profile']})")
_, a6c = lauf(None, h6, meldung(TABLET, lastDay=602, streak=2, bestStreak=2))
pruefe(a6c["profile"]["streak"] == 5, f"598–600 Handy + 601–602 Tablet = 5 ({a6c['profile']['streak']})")
pruefe(a6c["profile"]["bestStreak"] == 5, "Bestwert aus dem gemeinsamen Lauf")

print("7 Tagesziel: heute auf beiden Geräten")
_, a7 = lauf(None, meldung(HANDY, heute={"tag": 700, "n": 12}), meldung(TABLET, heute={"tag": 700, "n": 9}))
pruefe(a7["profile"]["todayCount"] == 21 and a7["profile"]["todayDay"] == 700, f"12 + 9 = 21: {a7['profile']}")
_, a7b = lauf(None, meldung(HANDY, heute={"tag": 699, "n": 30}), meldung(TABLET, heute={"tag": 700, "n": 9}))
pruefe(a7b["profile"]["todayCount"] == 9, "gestern zählt heute nicht mit")

print("8 Einstellungen: zuletzt geändert gewinnt")
b8, _ = lauf(b, meldung(TABLET, geaendert=True, einst={"settings": {"sound": False}, "goal": 30, "klasse": 6, "einstieg": 3}))
_, a8 = lauf(b8, meldung(HANDY, geaendert=False, einst={"settings": {"sound": True}, "goal": 25, "klasse": 5, "einstieg": 2}))
pruefe(a8["einst"]["goal"] == 30 and a8["einst"]["klasse"] == 6,
       f"Änderung vom Tablet bleibt, unverändertes Handy überschreibt nicht: {a8['einst']}")
_, a8b = lauf(None, meldung(HANDY, einst={"settings": {"x": 1}, "goal": 9, "avatar": {"name": "Blitz"}, "log": [1]}))
pruefe(set(a8b["einst"]) == {"settings", "goal"}, f"nur settings/goal/klasse/einstieg werden geteilt: {a8b['einst']}")
_, a8c = lauf(None, meldung(HANDY, einst={"settings": {"x": "y" * 5000}, "goal": 9}))
pruefe(a8c["einst"] is None, "Einstellungen ab 4000 Zeichen werden nicht übernommen")

print("9 Pakete: gleiche Fassung → Maximum, andere Fassung → Stand des Geräts gilt (Gegenprüfung 29.11.)")
_, a9 = lauf(None,
             meldung(HANDY, units={"u": {"stars": 2, "plays": 5, "sofort": 1, "pausiertBis": 10, "rev": "r1"}}),
             meldung(TABLET, units={"u": {"stars": 9, "plays": 1, "sofort": 3, "pausiertBis": 5, "rev": "r1"}}))
pruefe(a9["units"]["u"] == {"stars": 3, "plays": 5, "sofort": 3, "pausiertBis": 10, "rev": "r1"},
       f"Paket gleiche Fassung: {a9['units']['u']}")
b9r, _ = lauf(None, meldung(HANDY, units={"u": {"stars": 3, "plays": 9, "rev": "alt"}}))
_, a9r = lauf(b9r, meldung(TABLET, units={"u": {"stars": 0, "plays": 0, "rev": "neu"}}))
pruefe(a9r["units"]["u"]["stars"] == 0 and a9r["units"]["u"]["rev"] == "neu",
       f"neue Paketfassung setzt Sterne zurück, das Maximum hebt es nicht auf: {a9r['units']['u']}")
_, a9e = lauf(b9r, meldung(TABLET, units={"u": {"stars": 1, "plays": 1, "rev": ""}}))
pruefe(a9e["units"]["u"]["stars"] == 3 and a9e["units"]["u"]["rev"] == "alt",
       f"leeres rev ist kein Fassungswechsel: {a9e['units']['u']}")
_, a9b = lauf(None, meldung(HANDY, units={"u": {"stars": 1, "plays": 2, "pausiertBis": JETZT + 400 * abgleich.TAG_MS}}))
pruefe(a9b["units"]["u"]["pausiertBis"] == JETZT + 30 * abgleich.TAG_MS,
       f"pausiertBis höchstens jetzt + 30 Tage: {a9b['units']['u']}")

print("9b Denk-Check: unterbrochener Lauf bleibt beim weitesten Stand (Gegenprüfung 29.11.)")
def dc(n_a, fertig_a=0):
    return {"start": JETZT - 5000, "fertig": 0,
            "runde": {"A": {"fertig": fertig_a, "dims": {"zahl": {"folge": [{"id": f"q{i}", "stufe": 3, "o": 1, "ms": 1}
                                                                       for i in range(n_a)], "e": None, "z": 0}}},
                      "B": {"fertig": 0, "dims": {}}}}
b9d, _ = lauf(None, meldung(HANDY, denkcheck={"laeufe": [dc(3)], "benutzt": []}))
_, a9d = lauf(b9d, meldung(HANDY, denkcheck={"laeufe": [dc(4, fertig_a=JETZT - 1000)], "benutzt": []}))
r = a9d["denkcheck"]["laeufe"][0]["runde"]["A"]
pruefe(len(r["dims"]["zahl"]["folge"]) == 4 and r["fertig"] > 0, f"weiter gekommener Lauf gewinnt: {r}")
_, a9f = lauf(b9d, meldung(TABLET, denkcheck={"laeufe": [dc(1)], "benutzt": []}))
pruefe(len(a9f["denkcheck"]["laeufe"][0]["runde"]["A"]["dims"]["zahl"]["folge"]) == 3,
       "ein älterer Zwischenstand verdrängt den weiteren nicht")

print("9c Obergrenzen und endliche Summen")
viele = {f"b{i}" for i in range(500)}
_, a9g = lauf(None, meldung(HANDY, badges=sorted(viele)))
pruefe(len(a9g["profile"]["badges"]) <= 200, f"Abzeichen gedeckelt: {len(a9g['profile']['badges'])}")
_, a9h = lauf(None, meldung(HANDY, eigen={"xp": 1.7e308}), meldung(TABLET, eigen={"xp": 1.7e308}))
import math as _m
pruefe(_m.isfinite(a9h["profile"]["xp"]), f"Summe bleibt endlich: {a9h['profile']['xp']}")

print("10 Fertigkeit: h nur 0/1, höchstens 12; Stufen begrenzt")
_, a10 = lauf(None, meldung(HANDY, {"a": fk(2, 5, h=[1, 0, 2, "x", None, True] + [1] * 20),
                                    "b": {"l": 99, "t": "x", "c": -5, "h": "kaputt"}}))
pruefe(a10["skills"]["a"]["h"] == [1] * 12, f"h: nur 0/1, höchstens 12: {a10['skills']['a']['h']}")
pruefe(a10["skills"]["b"]["l"] == 5 and a10["skills"]["b"]["c"] == 0 and a10["skills"]["b"]["h"] == [],
       f"Werte begrenzt: {a10['skills']['b']}")

print("11 Abzeichen und Weiterlernen")
_, a11 = lauf(None, meldung(HANDY, badges=["first", "five"], lastUnitId="u1", aktiv=500),
              meldung(TABLET, badges=["first", "speak30"], lastUnitId="u9", aktiv=400))
pruefe(a11["profile"]["badges"] == ["first", "five", "speak30"], f"Abzeichen vereinigt: {a11['profile']['badges']}")
pruefe(a11["profile"]["lastUnitId"] == "u1", "Weiterlernen vom Gerät mit dem größten aktiv")

print("11b Tablet vor dem ersten Abgleich offline benutzt")
erst_tab = meldung(TABLET, {"a": fk(1, 900_000), "neu": fk(2, 900_000)}, {"xp": 30}, erst=True)
_, a11b = lauf(None, handy, erst_tab)
pruefe(a11b["skills"]["a"]["l"] == 5, f"gemeisterte Fertigkeit bleibt gemeistert: {a11b['skills']['a']}")
pruefe(a11b["skills"]["neu"]["l"] == 2, "Neues vom Tablet kommt dazu")
pruefe(a11b["profile"]["xp"] == 1230, f"XP addiert: {a11b['profile']['xp']}")
pruefe(a11b["profile"]["lastUnitId"] == "u1", "Weiterlernen bleibt beim Handy")
_, a11c = lauf(None, erst_tab, handy)
pruefe(a11c["skills"]["a"]["l"] == 5, f"auch in umgekehrter Reihenfolge: {a11c['skills']['a']}")
leeres_tablet = meldung(TABLET2, erst=True, lastUnitId="uX", aktiv=900_000)
_, a11d = lauf(b, leeres_tablet)
pruefe(a11d["profile"]["lastUnitId"] == "u1", "ein frisches Gerät ohne Gelerntes verschiebt lastUnitId nicht")

print("12 checkBoden: je Disziplin Maximum, Stufe 1..8")
_, a12 = lauf(None, meldung(HANDY, checkBoden={"rechnen": 3, "muster": 5}),
              meldung(TABLET, checkBoden={"rechnen": 6, "muster": 2, "x": 99, "y": 0, "z": "a", 7: 3}))
pruefe(a12["profile"]["checkBoden"] == {"rechnen": 6, "muster": 5, "x": 8},
       f"checkBoden: {a12['profile']['checkBoden']}")

print("13 Denk-Check: Läufe nach start vereinigt, benutzt vereinigt")
lf = lambda start, fertig: {"start": start, "fertig": fertig, "runde": {"A": {"fertig": 0, "dims": {}}}}
_, a13 = lauf(None,
              meldung(HANDY, denkcheck={"laeufe": [lf(10, 0), lf(20, 25)], "benutzt": ["a", "b"]}),
              meldung(TABLET, denkcheck={"laeufe": [lf(10, 15), lf(30, 0), "kaputt", {"start": "x"}],
                                         "benutzt": ["b", "c", 5, "z" * 41]}))
dc = a13["denkcheck"]
pruefe([x["start"] for x in dc["laeufe"]] == [10, 20, 30], f"Läufe sortiert: {dc['laeufe']}")
pruefe(dc["laeufe"][0]["fertig"] == 15, "gleicher start: der Lauf mit größerem fertig gewinnt")
pruefe(dc["benutzt"] == ["a", "b", "c"], f"benutzt vereinigt, nur Strings ≤ 40: {dc['benutzt']}")
viele = [lf(i, i) for i in range(1, 30)]
_, a13b = lauf(None, meldung(HANDY, denkcheck={"laeufe": viele, "benutzt": [f"id{i}" for i in range(700)]}))
pruefe([x["start"] for x in a13b["denkcheck"]["laeufe"]] == list(range(20, 30)), "höchstens 10 Läufe (die jüngsten)")
pruefe(len(a13b["denkcheck"]["benutzt"]) == 600 and a13b["denkcheck"]["benutzt"][-1] == "id699",
       "höchstens 600 benutzt")
_, a13c = lauf(None, meldung(HANDY, denkcheck={"laeufe": [{"start": 5, "fertig": 0, "x": "y" * 60000}], "benutzt": []}))
pruefe(a13c["denkcheck"]["laeufe"] == [], "überdimensionierter Lauf wird verworfen")

print("14 wishesDone: Vereinigung nach (ziel,id,t), höchstens 200")
w = lambda i, t=1: {"ziel": "z", "id": f"i{i}", "t": t}
_, a14 = lauf(None, meldung(HANDY, wishesDone=[w(1), w(2)]),
              meldung(TABLET, wishesDone=[w(2), w(3), w(1, t=2), {"ziel": "z"}, "x"]))
pruefe([(x["id"], x["t"]) for x in a14["wishesDone"]] == [("i1", 1), ("i2", 1), ("i3", 1), ("i1", 2)],
       f"wishesDone: {a14['wishesDone']}")
_, a14b = lauf(None, meldung(HANDY, wishesDone=[w(i) for i in range(300)]))
pruefe(len(a14b["wishesDone"]) == 200, "höchstens 200 Wünsche")

print("15 Kaputte Meldungen")
for k in (None, [], {"stand": {}}, {"dev": ""}, {"dev": "kein-hex"}, {"dev": 5}, {"dev": "../../etc/passwd"}):
    pruefe(kaputt(k), f"abgelehnt: {k!r}")
_, a15 = lauf(None, meldung(HANDY, {"a": {"l": 3, "t": float("inf"), "d": float("inf")}},
                            {"xp": float("inf")}, aktiv=float("inf"), bestCombo=float("inf"),
                            lastDay=float("inf"), checkBoden={"a": float("inf")},
                            wishesDone=[{"ziel": "z", "id": "i", "t": float("inf")}],
                            einst={"settings": {"a": float("inf")}, "goal": float("inf")}))
roh = _json.dumps(a15)
pruefe("Infinity" not in roh and "NaN" not in roh, "keine unendlichen Werte in der Antwort")
pruefe(a15["profile"]["xp"] == 0 and a15["stats"]["bestCombo"] == 0, "XP/bestCombo inf zählen nicht")
pruefe(a15["einst"] is None, "Einstellungen mit inf werden nicht übernommen")
_, a15b = lauf(None, meldung(HANDY, {"a": fk(5, JETZT + 365 * abgleich.TAG_MS)}, lastDay=1400, streak=3,
                             heute={"tag": 5000, "n": 3},
                             denkcheck={"laeufe": [lf(JETZT + 10**9, JETZT + 10**9)], "benutzt": []}),
               meldung(TABLET, {"a": fk(2, JETZT - 1000)}))
pruefe(a15b["skills"]["a"]["t"] <= JETZT, f"Zukunftszeit gekappt: {a15b['skills']['a']}")
pruefe(a15b["profile"]["lastDay"] <= 1001, f"Zukunftstag gekappt: {a15b['profile']['lastDay']}")
pruefe(a15b["profile"]["todayDay"] <= 1001, f"Zukunfts-Tagesziel gekappt: {a15b['profile']['todayDay']}")
pruefe(all(x["start"] <= JETZT for x in a15b["denkcheck"]["laeufe"]), "Lauf-Zeiten gekappt")
for k in ({"dev": HANDY, "stand": {"badges": 5}}, {"dev": HANDY, "stand": {"skills": {"a": {"l": 1e999}}}},
          {"dev": HANDY, "stand": {"units": []}}, {"dev": HANDY, "eigen": [1]}, {"dev": HANDY, "stand": []},
          {"dev": HANDY, "stand": {"checkBoden": [], "denkcheck": 7, "wishesDone": {}, "einst": 3}},
          {"dev": HANDY, "stand": {"skills": {5: 1, "x": None, "y": []}}}):
    try:
        abgleich.aufnehmen(None, k, JETZT)
        pruefe(True, "")
    except Exception as e:  # noqa: BLE001
        pruefe(False, f"robust gegen {k}: {e!r}")

print("16 Kein Würfelfuchs-Name: avatar wird weder angenommen noch zurückgegeben")
m16 = meldung(HANDY, avatar={"name": "GEHEIMNAME"})
m16["avatar"] = {"name": "GEHEIMNAME"}
b16, a16 = lauf(None, m16)
pruefe("GEHEIMNAME" not in _json.dumps(a16) and "GEHEIMNAME" not in _json.dumps(b16),
       "avatar taucht weder im Bestand noch in der Antwort auf")

print("17 Ablage: Gruppen getrennt, Name Pflicht, Rechte, Sicherung")
with tempfile.TemporaryDirectory(prefix="mathcraft-abgleich-test-") as tmp:
    home = Path(tmp) / "privat"
    t0 = dt.datetime(2026, 11, 29, 12, 0, 0)
    ant = lambda m, t=t0: abgleich.stand_aufnehmen(home, m, t)
    ant(meldung(HANDY, {"a": fk(4, 100)}, {"xp": 500}, name="Erik"))
    a17 = ant(meldung(TABLET, {"b": fk(2, 100)}, {"xp": 20}, name=" erik "))
    pruefe(a17["profile"]["xp"] == 520 and set(a17["skills"]) == {"a", "b"} and a17["geraete"] == 2,
           f"gleicher Name (Groß/Klein, Leerzeichen egal) teilt den Stand: {a17['profile']}")
    a17b = ant(meldung(TABLET2, {"z": fk(1, 5)}, {"xp": 7}, name="Tester"))
    pruefe(a17b["profile"]["xp"] == 7 and set(a17b["skills"]) == {"z"} and a17b["geraete"] == 1,
           f"Gerät \"Tester\" sieht nichts von \"Erik\": {a17b['profile']}")
    a17c = ant(meldung(HANDY, {}, name="Erik"))
    pruefe(set(a17c["skills"]) == {"a", "b"} and "z" not in a17c["skills"], "Erik sieht nichts von Tester")
    for leer_name in ("", "   ", None, 5, "\u0007\u0008"):
        try:
            ant(meldung(HANDY, name=leer_name))
            pruefe(False, f"ohne Namen abgelehnt: {leer_name!r}")
        except abgleich.NameFehlt:
            pruefe(True, "")
    vorher = sorted(p.name for p in (home / "stand").iterdir())
    try:
        ant({"dev": HANDY, "name": "Erik", "stand": {"skills": {"a": {"l": float("inf")}}}, "eigen": [1], "x": "y"})
    except ValueError:
        pass
    pruefe(sorted(p.name for p in (home / "stand").iterdir()) == vorher, "kaputte Meldung schreibt nichts")
    dateien = [p for p in (home / "stand").glob("*.json")]
    pruefe(len(dateien) == 2, f"je Gruppe eine Datei: {[p.name for p in dateien]}")
    pruefe(all(len(p.stem) == 64 for p in dateien), "Dateiname ist der sha256 der Gruppe")
    pruefe(not any("erik" in p.name.lower() for p in home.rglob("*")), "kein Klarname im Dateinamen")
    pruefe(all(stat.S_IMODE(p.stat().st_mode) == 0o600 for p in home.rglob("*") if p.is_file()),
           "alle Dateien 0600")
    pruefe(all(stat.S_IMODE(p.stat().st_mode) == 0o700 for p in [home / "stand", home / "stand-sicherung"]),
           "Verzeichnisse 0700")
    pruefe(not list(home.rglob("*.tmp")), "keine .tmp-Reste")
    sich = home / "stand-sicherung"
    erst = list(sich.glob("*_erstmeldung_*"))
    pruefe(len(erst) == 3, f"Erstmeldung je Gerät gesichert: {[p.name for p in erst]}")
    pruefe(len(list(sich.glob("bestand_*"))) == 1, "Bestand einmal am Tag gesichert (ab dem zweiten Kontakt der Gruppe)")
    ant(meldung(HANDY, {}, name="Erik"), t0 + dt.timedelta(hours=3))
    pruefe(len(list(sich.glob("bestand_*"))) == 1, "am selben Tag nicht noch einmal")
    ant(meldung(HANDY, {}, name="Erik"), t0 + dt.timedelta(days=1))
    pruefe(len(list(sich.glob("bestand_*"))) == 2, "am nächsten Tag ein neuer Tagesstand")
    pruefe(len(list(sich.glob("*_erstmeldung_*"))) == 3, "Erstmeldung nur beim ersten Kontakt")
    # Obergrenze 30
    for i in range(40):
        ant(meldung(f"{i:016x}", {}, name="Viele"), t0 + dt.timedelta(seconds=i))
    pruefe(len(list(sich.glob("*_erstmeldung_*"))) == 30, "höchstens 30 Erstmeldungen")
    # Unlesbarer Bestand: Fehler statt stilles Neuanfangen
    for p in (home / "stand").glob("*.json"):
        p.write_text("{kaputt", "utf-8")
    try:
        ant(meldung(HANDY, {}, name="Erik"))
        pruefe(False, "unlesbarer Bestand wird nicht überschrieben")
    except RuntimeError:
        pruefe(True, "")
    pruefe(all(p.read_text("utf-8") == "{kaputt" for p in (home / "stand").glob("*.json")),
           "unlesbarer Bestand bleibt unverändert liegen")

print()
print(f"{N - len(FEHLER)}/{N} Prüfungen bestanden")
sys.exit(1 if FEHLER else 0)
