# -*- coding: utf-8 -*-
"""Bonuszeit einlösen, und je Kind ein eigener Tutorplan und eigene Wünsche.

App (Handy und Tablet) und echter Wegwerf-Dienst auf 127.0.0.1; das Konto selbst
ist ein Schein-Dienst mit derselben Schnittstelle. Das echte Konto wird nie berührt.

   Aufruf: .venv/bin/python build/konto_test.py [--fotos ORDNER]
"""
import contextlib, json, os, sqlite3, sys, tempfile, threading, time
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "build"))
import geraete_test as G
import testhilfe as T
from eltern_test import HttpsDienst

FOTOS = Path(sys.argv[sys.argv.index("--fotos") + 1]) if "--fotos" in sys.argv else None
HEUTE = datetime.now().date().isoformat()


class Schein:
    """Schein-Konto: zählt je Kind Sekunden und Einlösungen, wie der echte Dienst."""

    def __init__(self):
        self.kinder, self.anfragen, self.modus, self.zurueck = {}, [], "gut", 0
        aussen = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a): pass

            def do_POST(self):
                d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                _, _, kind, tat = self.path.split("/")
                aussen.anfragen.append((kind, tat, d, self.headers.get("Content-Type"), self.headers["Host"]))
                k = aussen.kinder.setdefault(kind, {"tage": {}, "weg": []})
                code, a = 200, None
                if aussen.modus == "kaputt":
                    code, a = 500, {}
                elif tat == "lernzeit":
                    for t, s in d["tage"].items(): k["tage"][t] = max(k["tage"].get(t, 0), s)
                elif aussen.modus == "fremd":
                    a = {"status": "ok"}
                elif aussen.modus == "nein":
                    code, a = 409, {"fehler": "Heute geht es nicht mehr. Morgen wieder!"}
                elif not any(e["anfrage"] == d["anfrage"] for e in k["weg"]):
                    k["weg"].append(dict(d, zustand="offen", um=time.time()))
                if aussen.modus == "stumm" and tat == "einloesen":
                    time.sleep(6)          # angenommen, aber die Antwort kommt zu spät
                if aussen.modus == "traege" and tat == "lernzeit":
                    a = aussen.sicht(kind); aussen.modus = "gut"; time.sleep(1.5)          # veralteter Stand kommt verspätet an
                roh = json.dumps(a if a is not None else aussen.sicht(kind)).encode()
                try:
                    self.send_response(code); self.send_header("Content-Length", str(len(roh))); self.end_headers(); self.wfile.write(roh)
                except OSError: pass

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def sicht(self, kind):
        k = self.kinder[kind]
        for e in k["weg"]:
            if e["zustand"] == "offen" and time.time() - e["um"] > 1:
                e["zustand"] = "fehlgeschlagen" if self.modus == "fehlschlag" else "gebucht"
        stand = sum(k["tage"].values()) // 60 - sum(e["minuten"] for e in k["weg"] if e["zustand"] != "fehlgeschlagen")
        l = k["weg"][-1] if k["weg"] else None
        return {"stand": stand, "herkunft": {}, "heute_moeglich": stand // 5 * 5, "schritt": 5, "gestern_zurueck": self.zurueck, "letzte": l and {x: l[x] for x in ("anfrage", "minuten", "zustand")}}


def ablauf(fassung):
    from playwright.sync_api import sync_playwright
    aus = []
    t = lambda name, gut, info="": aus.append((f"{fassung}: {name}", bool(gut), "" if gut else str(info)[:400]))
    port = G.PORT = T.freier_port()
    schein, tele = Schein(), Path(tempfile.mkdtemp(prefix="mathcraft_konto_"))
    dienst = HttpsDienst(port, tele)
    app = ROOT / ("index.html" if fassung == "Handy" else "index-tablet.html")
    masse = (390, 780) if fassung == "Handy" else (1280, 752)
    try:
        assert dienst.start() and dienst.anmelden()
        def freie_bahn():          # die Prüfung fragt viel schneller als ein Kind: Minutengrenze des Dienstes leeren
            while dienst.prozess.poll() is None:
                with contextlib.suppress(sqlite3.Error), sqlite3.connect(dienst.zustand / "access.sqlite3", timeout=2) as db:
                    db.execute("DELETE FROM limits WHERE bucket LIKE 'device-minute:%'")
                time.sleep(1)
        threading.Thread(target=freie_bahn, daemon=True).start()
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            alex, f1 = G.geraet(b, dienst, "Alex", app); bea, f2 = G.geraet(b, dienst, "Bea", app)
            alex.set_viewport_size({"width": masse[0], "height": masse[1]})
            alex.evaluate("() => { KD_FRISTEN.takt = 300; }")
            dev, devb = (p.evaluate("() => S.dev") for p in (alex, bea))
            text = lambda sel="#app": alex.inner_text(sel).replace("\n", " ")
            def foto(name):
                if FOTOS: FOTOS.mkdir(parents=True, exist_ok=True); alex.wait_for_timeout(350); alex.screenshot(path=str(FOTOS / f"{fassung}_{name}.png"))
            def lernen(p, sek):
                p.evaluate("s => { S.zeit.tage[tagKey(Date.now())] = s; save(); render(); }", sek); G.abgleich(p); p.wait_for_timeout(500)

            lernen(alex, 47 * 60 + 5)
            t("Ohne eingerichtetes Konto: nur die Minuten, kein Knopf", "47" in text() and "inlösen" not in text() and alex.evaluate("S.konto") is None, text()[:200])
            t("Ohne Einrichtung geht keine Anfrage hinaus", not schein.anfragen)
            einst = dienst.zustand / "konto.json"
            einst.write_text(json.dumps({"url": "http://192.0.2.1:80", "geraete": {dev: "K1"}}), "utf-8")
            G.abgleich(alex); t("Eine Adresse außerhalb dieses Rechners gilt nicht", alex.evaluate("S.konto") is None)
            einst.write_text(json.dumps({"url": schein.url, "geraete": {dev: "K1"}}), "utf-8")
            lernen(alex, 47 * 60 + 5)
            a = schein.anfragen[-1]
            t("Gemeldet werden Sekunden je Tag, in der vereinbarten Form",
              a[:4] == ("K1", "lernzeit", {"quelle": "MathCraft", "tage": {HEUTE: 2825}}, "application/json") and a[4].startswith("127.0.0.1"), a)
            t("47 Minuten gelernt sind 47 Minuten Guthaben", alex.evaluate("S.konto.stand") == 47 and "47" in text() and "inlösen" in text(), text()[:300])
            foto("start")
            lernen(bea, 600)
            t("Das andere Kind sieht kein fremdes Guthaben", bea.evaluate("S.konto") is None and {x[0] for x in schein.anfragen} == {"K1"})

            # Einlösen: Menge frei wählbar, Rest bleibt
            alex.click("button:has-text('inlösen')"); alex.wait_for_timeout(500)
            t("Dialog: Guthaben, 30 Minuten vorgeschlagen, für alle Geräte", "47 Minuten" in text("#kdlg") and "30 Minuten einlösen" in text("#kdlg") and "alle deine Geräte zusammen" in text("#kdlg"), text("#kdlg"))
            kasten = alex.evaluate("() => { const r = document.querySelector('.kd').getBoundingClientRect(); return r.top >= 0 && r.left >= 0 && r.bottom <= innerHeight && r.right <= innerWidth && document.querySelector('.kd').scrollWidth <= document.querySelector('.kd').clientWidth; }")
            t("Dialog passt auf den Bildschirm", kasten); foto("dialog")
            alex.click("button[aria-label=mehr]"); alex.click("button[aria-label=mehr]"); alex.click("button[aria-label=mehr]")
            t("Mehr als das Guthaben geht nicht", "45 Minuten einlösen" in text("#kdlg") and alex.is_disabled("button[aria-label=mehr]"), text("#kdlg"))
            for _ in range(5): alex.click("button[aria-label=weniger]")
            t("Weniger geht auch", "20 Minuten einlösen" in text("#kdlg"), text("#kdlg"))
            alex.evaluate("() => { kontoEinloesen(); kontoEinloesen(); }")         # Doppeltipp
            alex.wait_for_timeout(200); t("Solange es läuft, ist der Knopf gesperrt", alex.is_disabled(".klos")); foto("laeuft")
            alex.wait_for_timeout(2500)
            weg = schein.kinder["K1"]["weg"]
            t("Doppelt getippt, einmal eingelöst: 20 Minuten", [e["minuten"] for e in weg] == [20], weg)
            t("Der Rest bleibt auf dem Konto", "27 Minuten" in text("#kdlg") and "sind da" in text("#kdlg"), text("#kdlg")); foto("fertig")

            # Absage, Fehlschlag, Ausfall
            schein.modus = "nein"; alex.click(".klos"); alex.wait_for_timeout(700)
            t("Absage: der Satz des Kontos steht da, nichts ist weg", "Morgen wieder!" in text("#kdlg") and len(weg) == 1, text("#kdlg"))
            schein.modus = "fehlschlag"; alex.click(".klos"); alex.wait_for_timeout(2500)
            t("Fehlschlag: Minuten sind noch da", "nicht geklappt" in text("#kdlg") and alex.evaluate("S.konto.stand") == 27, text("#kdlg"))
            schein.modus = "kaputt"; alex.click(".klos"); alex.wait_for_timeout(700)
            t("Konto fällt aus: ruhiger Satz, Stand bleibt", "antwortet nicht" in text("#kdlg") and alex.evaluate("S.konto.stand") == 27, text("#kdlg"))
            schein.modus = "fremd"; alex.click(".klos"); alex.wait_for_timeout(700)
            t("Ein fremdes Programm auf dem Port gilt als nicht erreichbar", "antwortet nicht" in text("#kdlg") and alex.evaluate("S.konto.stand") == 27, text("#kdlg"))
            schein.modus = "stumm"; n = len(weg); alex.click(".klos"); alex.wait_for_timeout(5500)
            schein.modus = "gut"; alex.click(".klos"); alex.wait_for_timeout(2500)
            t("Antwort verloren, noch einmal getippt: nur einmal abgezogen", len(weg) == n + 1 and "sind da" in text("#kdlg"), [weg, text("#kdlg")])
            # Antwort verloren, dann andere Menge oder Neustart: trotzdem nie doppelt
            G.adresse(alex, f"127.0.0.1:{port}")
            schein.modus = "stumm"; n = len(weg); alex.evaluate("() => { KD_FRISTEN.holen = 1500; kdMenge(10); }"); alex.click(".klos"); alex.wait_for_timeout(1900)
            t("Unklar: andere Menge ist gesperrt", all(alex.is_disabled(x) for x in ("button[aria-label=mehr]", "button[aria-label=weniger]", ".kalles")) and "Noch einmal: 10 Minuten" in text("#kdlg"), text("#kdlg"))
            t("Unklar: gemerkt für den Neustart", alex.evaluate("() => JSON.parse(localStorage.getItem(KEY)).kontoOffen.minuten === 10 && ausRoh(JSON.parse(localStorage.getItem(KEY))).kontoOffen.anfrage === S.kontoOffen.anfrage"))
            alex.evaluate("() => { S = ausRoh(JSON.parse(localStorage.getItem(KEY))); kontoZu(); KD.text = ''; KD.min = 0; KD_FRISTEN.holen = 12000; }")   # wie nach einem Neustart
            schein.modus = "gut"; alex.evaluate("() => kontoOeffnen()"); alex.wait_for_timeout(1800)
            t("Der nächste Kontostand klärt es: einmal abgezogen, nichts mehr offen", len(weg) == n + 1 and alex.evaluate("S.kontoOffen") is None, [weg[n:], alex.evaluate("S.kontoOffen")])
            lernen(alex, 120 * 60); schein.modus = "traege"; n = len(weg); alex.evaluate("() => { kontoHolen(); kdMenge(30); kontoEinloesen(); }"); alex.wait_for_timeout(1900)
            gesperrt = alex.is_disabled(".klos") or alex.evaluate("S.konto.letzte.minuten") == 30
            t("Eine verspätete Standabfrage überschreibt das Einlösen nicht", gesperrt and [e["minuten"] for e in weg[n:]] == [30] and alex.evaluate("S.konto.stand") < 100, alex.evaluate("S.konto")); schein.modus = "gut"; alex.wait_for_timeout(4500)
            alex.evaluate("() => { S.kontoOffen = {anfrage:'versuch2versuch2', minuten:5, davor:S.konto.letzte.anfrage, um:Date.now() - 120000}; KD_FRISTEN.holen = 1000; kdZeigen(); }")
            schein.modus = "stumm"; n = len(weg); alex.evaluate("() => { kontoHolen(); kontoEinloesen(); }"); alex.wait_for_timeout(1500)
            t("Zweiter Versuch neben einer Standabfrage: Kennung bleibt", alex.evaluate("(S.kontoOffen || {}).anfrage") == "versuch2versuch2", alex.evaluate("S.kontoOffen"))
            schein.modus = "gut"; alex.evaluate("() => { KD_FRISTEN.holen = 12000; }"); alex.click(".klos"); alex.wait_for_timeout(2500)
            t("… und zieht nur einmal ab", len(weg) == n + 1, weg[n:])
            alex.evaluate("() => { S.kontoOffen = {anfrage:'nieangekommen', minuten:5, davor:S.konto.letzte.anfrage, um:Date.now()}; }")
            alex.evaluate("async () => { await kontoHolen(); }"); r = alex.evaluate("!!S.kontoOffen")
            alex.evaluate("async () => { S.kontoOffen.um -= 61000; await kontoHolen(); }")
            t("Nie angekommen: erst nach einer Minute freigegeben", r and alex.evaluate("S.kontoOffen") is None)
            alex.evaluate("() => { S.kontoOffen = {anfrage:'schonueberholt', minuten:5, davor:'aelter00', um:0}; return kontoHolen(); }")
            t("Hat ein anderes Gerät inzwischen eingelöst, bleibt es offen", alex.evaluate("!!S.kontoOffen")); alex.evaluate("() => { S.kontoOffen = null; kdZeigen(); }")
            alex.click(".kzu"); t("Schließen", alex.evaluate("!document.getElementById('kdlg')"))
            schein.zurueck = 20; lernen(alex, 120 * 60)
            t("Nicht genutzte Zeit: das Kind erfährt es", "20 Minuten sind zurück auf deinem Konto" in text(), text()[:400])
            schein.srv.shutdown(); schein.srv.server_close(); lernen(alex, 121 * 60)
            t("Konto-Dienst weg: Abgleich und App laufen weiter", alex.evaluate("() => STAND.stand") == "" and "inlösen" in text(), alex.evaluate("() => STAND.stand"))
            alex.reload(); alex.wait_for_timeout(500)
            t("Der letzte Stand übersteht einen Neustart", alex.evaluate("() => S.konto.stand > 0"))

            # Tutorplan und Wünsche je Kind
            skill = alex.evaluate("() => SKILLS[0].id")
            senden = lambda p: (p.evaluate("async () => { logEvent('n', {u:'', k:SKILLS[0].id, g:1, ms:1}); await syncNow(true); }"), p.wait_for_timeout(300))
            senden(bea)
            def wunsch(d, art): return dienst.formular("/wunsch", {"ziel": "skill", "id": skill, "art": art, "spieler": d})
            r = wunsch(devb, "jetzt")
            t("Wunsch für Bea: danach steht wieder Bea da", r.status == 303 and f"spieler={devb}" in r.header["Location"], r.header.get("Location"))
            t("Ohne Angabe des Kindes wird nichts gesetzt", dienst.formular("/wunsch", {"ziel": "skill", "id": skill, "art": "mehr"}).status == 400)
            t("Unbekanntes Gerät wird abgelehnt", wunsch("0" * 16, "mehr").status == 400)
            ordner = {d: next(p for p in (dienst.zustand / "stand").glob("*.json") if d in json.loads(p.read_text())["geraete"]) for d in (dev, devb)}
            plan = {"v": 1, "t": 1, "beobachtung": "x", "eltern": "Satz nur für Alex", "plan": [{"skill": skill, "art": "vor", "grund": "Probe"}], "erzeugen": [], "denkcheck": {"anfordern": False, "bereiche": []}, "grundlage": {"antworten": 10}, "datum": "28.12.2026 10:00"}
            ziel = dienst.plan.parent / "kind" / json.loads(ordner[dev].read_text())["kid"] / dienst.plan.name
            ziel.parent.mkdir(parents=True, exist_ok=True); ziel.write_text(json.dumps(plan), "utf-8")
            alex.evaluate("k => { AUTH = k; }", {"dev": dev, "key": dienst.koppeln(dev), "server": f"https://127.0.0.1:{port}", "expires": int(time.time()) + 3600, "loaded": True, "note": ""})
            G.adresse(alex, f"127.0.0.1:{port}")
            for p in (alex, bea): senden(p)
            r = [p.evaluate("() => [S.wishes.map(w => w.art), S.plan.map(p => p.grund)]") for p in (alex, bea)]
            t("Jedes Kind bekommt nur eigene Wünsche und eigenen Plan", r == [[[], ["Probe"]], [["jetzt"], []]], r)
            s = [dienst.get(f"/eltern?spieler={d}").text for d in (dev, devb)]
            t("Die Elternseite zeigt je Kind den eigenen Plan", ["Satz nur für Alex" in x for x in s] == [True, False])
            t("keine JS-Fehler", not (f1 + f2), (f1 + f2)[:2]); b.close()
    except Exception as e:
        t("durchgelaufen", False, repr(e))
    finally:
        dienst.stop()
    return aus


_UMZUG = r"""
import json, os, sys, time
from pathlib import Path
home = Path(sys.argv[1]); sys.path.insert(0, sys.argv[2])
import abgleich, kinder, lehrer as L, speicher as SP
d = lambda c: c * 16
def melde(dev, name): abgleich.stand_aufnehmen(home, {"v": 1, "dev": d(dev), "name": name, "stand": {}})
def ev(dev, n, name): SP.schreibe(d(dev), [{"e": "a", "i": i, "t": 1000 * i, "u": "x", "k": "k", "g": 1, "y": "zahl", "o": 1, "ms": 5000, "r": 0, "h": 0} for i in range(1, n + 1)], {}, int(time.time() * 1000), name)
aus = {}
ev("a", 5, "Alex"); ev("b", 2, "Bea"); ev("c", 4, "alex"); ev("d", 1, "")
SP.wunsch_setzen("skill", "alt", "mehr", 1); L.schreib_plan({"plan": [1]}); L.AUTO_PROTOKOLL.write_text("[1]")
aus["vorher"] = kinder.kreise(home) == [] and kinder.kreis_von(home, d("a")) is None
melde("b", "Bea"); melde("a", "Alex"); melde("e", "Alex")
ks = kinder.kreise(home); wer = {frozenset(x[0] for x in k.geraete): k for k in ks}
aus["kreise"] = sorted("".join(sorted(k)) for k in wer) == ["ace", "b"]
alex, bea = kinder.kreis_von(home, d("a")), kinder.kreis_von(home, d("b"))
def sicht(k):
    with SP.im_kreis(k): return [len(SP.wuensche_lesen()), bool(L.lies_plan()), len(SP.alle_ereignisse()), SP.zaehlstand()["geraete"], L.AUTO_PROTOKOLL.exists() and SP.kreisdatei(L.AUTO_PROTOKOLL).exists()]
aus["erbe"] = [sicht(alex), sicht(bea)] == [[1, True, 9, 2, True], [0, False, 2, 1, False]] or [sicht(alex), sicht(bea)]
aus["alte_da"] = SP.WUENSCHE.exists() and L.PLAN.exists()
with SP.im_kreis(alex): SP.wunsch_loeschen("skill", "alt")
kinder.kreise(home); aus["einmalig"] = sicht(kinder.kreis_von(home, d("a")))[0] == 0
abgleich.stand_aufnehmen(home, {"v": 1, "dev": d("a"), "name": "Lexi", "umbenannt": True, "stand": {}})
aus["umbenannt"] = kinder.kreis_von(home, d("a")).kid == alex.kid
allein = kinder.kreis_von(home, d("f")); aus["fremd"] = allein.geraete == {d("f")} and sicht(allein)[:3] == [0, False, 0]
# Ein Gerät in zwei Beständen (aus 1.27/1.28): es zählt der jüngere, egal wie die Dateien heißen
import tempfile
def doppelt(alt, neu):
    h = Path(tempfile.mkdtemp()); (h / "stand").mkdir()
    for n, (name, um) in enumerate(((alt, 1), (neu, 2))):
        (h / "stand" / (name * 64 + ".json")).write_text(json.dumps({"kid": name, "geraete": {d("a"): {"zuletzt": um, "zeit": {"2026-12-28": um}}, d(str(n)): {"zuletzt": 1}}}))
    import bildschirmzeit as B
    (h / "konto.json").write_text(json.dumps({"url": "http://127.0.0.1:81", "geraete": {d("a"): "neu", d("0"): "alt"}}))
    konten = [B._adresse(h, kinder.bestand_von(h, d(x))).rsplit("/", 1)[1] for x in ("a", "0", "1")]
    k = kinder.kreise(h); return konten == ["neu", "alt", "neu"] and abgleich.lernsekunden(kinder.bestand_von(h, d("0"))) == {} and kinder.kreis_von(h, d("a")).kid == neu == kinder.bestand_von(h, d("a"))["kid"] and sum(d("a") in x.geraete for x in k) == 1
aus["doppelt"] = doppelt("1", "2") and doppelt("2", "1")
def wirft(dev):
    try: kinder.kreis_gewaehlt(home, dev); return False
    except ValueError: return True
aus["wahl"] = wirft("") and wirft("../../x") and wirft(d("9")) and kinder.kreis_gewaehlt(home, d("b")).kid == bea.kid
L.denk_nach = lambda **k: (aus.__setitem__("faden", SP.kreis() == bea) or None, ["ok"])
L.faellig = lambda: True
import threading
with SP.im_kreis(bea): L.vielleicht_nachdenken()
# Erbe: ausgeblendete Geräte zählen nicht, ein noch nicht abgeglichenes Kind mit mehr Antworten geht vor
def frisch():
    h = Path(tempfile.mkdtemp()); SP.TELE = h / "t"; SP.TELE.mkdir(); SP.WUENSCHE = SP.TELE / "wuensche.json"; SP.IGNORIERT = SP.TELE / "ign.json"; SP._cache["stand"] = None
    L.PLAN = h / "plan.json"; L.AUTO_PROTOKOLL = h / "auto.json"; return h
def hat_wunsch(h, dev):
    with SP.im_kreis(kinder.kreis_von(h, d(dev))): return len(SP.wuensche_lesen())
def melde_in(h, dev, name): abgleich.stand_aufnehmen(h, {"v": 1, "dev": d(dev), "name": name, "stand": {}})
merk = (SP.TELE, SP.WUENSCHE, SP.IGNORIERT, L.PLAN, L.AUTO_PROTOKOLL)
h = frisch(); ev("a", 5, "Alex"); ev("b", 1, "Bea"); ev("c", 9, "Bea"); SP.ignoriert_setzen(d("c"), True); SP.wunsch_setzen("skill", "alt", "mehr", 1)
melde_in(h, "a", "Alex"); melde_in(h, "b", "Bea"); aus["test_zaehlt_nicht"] = [hat_wunsch(h, "a"), hat_wunsch(h, "b")] == [1, 0]
h = frisch(); ev("a", 5, "Alex"); ev("b", 1, "Bea"); SP.wunsch_setzen("skill", "alt", "mehr", 1)
melde_in(h, "b", "Bea"); r = [hat_wunsch(h, "b"), (h / "kinder.json").exists()]; melde_in(h, "a", "Alex"); aus["erbe_wartet"] = r + [hat_wunsch(h, "a"), hat_wunsch(h, "b")] == [0, False, 1, 0]
SP.TELE, SP.WUENSCHE, SP.IGNORIERT, L.PLAN, L.AUTO_PROTOKOLL = merk; SP._cache["stand"] = None
import eltern as E, auswertung as A
sitz = [{"e": "s", "i": i, "t": 10 + i, "u": "x", "n": 0, "c": 0, "z": 2} for i in (1, 2, 3)]
SP_alle = SP.alle_ereignisse; SP.alle_ereignisse = lambda: sitz
def status(z):
    for e in sitz: e["z"] = z
    return E._wunsch_status({"ziel": "skill", "id": "k", "art": "jetzt", "t": 1, "status": ""}, {"k": ["x"]}, {"n": 0})[0]
def posten(z):
    for e in sitz: e["z"] = z
    return E._planposten_status("k", 1, {"k": ["x"]}, {"x"})
aus["pause2"] = [posten(1), posten(2)] == ["verweigert", "dran"] and [L.kurz_abgebrochen([dict(sitz[0], z=z)], 0) for z in (1, 2)] == [True, False] \
    and [A.nordstern([dict(sitz[0], z=z)])["kurz"] for z in (1, 2)] == [1, 0]
aus["pause"] = "verweigert" in status(1) and "verweigert" not in status(2) and not any(x["abgebrochen"] for x in A.sitzungen(sitz))
SP.alle_ereignisse = SP_alle
[f.join(5) for f in threading.enumerate() if f is not threading.current_thread()]
(home / "stand" / ("f" * 64 + ".json")).write_text("{kaputt")
try: kinder.kreise(home); aus["kaputt"] = False
except ValueError: aus["kaputt"] = True
print(json.dumps(aus))
"""


def umzug(_=None):
    """Von einem Plan für alle zu je einem: Zuordnung alter Geräte, Übernahme, Grenzfälle."""
    import subprocess
    home = Path(tempfile.mkdtemp(prefix="mathcraft_umzug_"))
    env = dict(os.environ, MC_STATE_HOME=str(home), MC_TELE=str(home / "telemetrie"), MC_PLAN=str(home / "tutorplan.json"))
    r = subprocess.run([sys.executable, "-c", _UMZUG, str(home), str(ROOT / "tutor")], env=env, capture_output=True, text=True, timeout=60)
    try: d = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError): return [("Umzug läuft durch", False, r.stderr[-600:])]
    namen = {"vorher": "Ohne Lernstände bleibt alles gemeinsam", "kreise": "Alte Geräte kommen nach Namen zum richtigen Kind",
             "erbe": "Plan und Wünsche von früher bekommt das Kind mit den meisten Antworten", "alte_da": "Die alten Dateien bleiben liegen",
             "einmalig": "Übernommen wird nur einmal", "umbenannt": "Umbenennen ändert die Zuordnung nicht", "fremd": "Ein Gerät ohne Lernstand bleibt für sich",
             "wahl": "Elternseite: nur eindeutige, bekannte Kinder", "faden": "Der Tutor im Hintergrund plant für das richtige Kind", "doppelt": "Gerät in zwei Beständen: es gilt der jüngere",
             "test_zaehlt_nicht": "Ausgeblendete Geräte bestimmen das Erbe nicht", "erbe_wartet": "Das Erbe wartet auf das bisherige Kind",
             "pause": "Von allein geschlossen heißt nirgends weggetippt", "pause2": "… auch nicht für Tutor, Planposten und Kennzahl", "kaputt": "Unlesbarer Stand: Abbruch statt Raten"}
    return [(namen[k], d.get(k) is True, d.get(k)) for k in namen]


def main():
    with ProcessPoolExecutor(3) as ex:
        teile = [ex.submit(ablauf, "Handy"), ex.submit(ablauf, "Tablet"), ex.submit(umzug)]
        alle = [x for f in teile for x in f.result()]
    for name, gut, info in alle:
        print("  ✓" if gut else "  ✗", name, "" if gut else f"→ {info}")
    gut = sum(x[1] for x in alle)
    print(f"\n{gut}/{len(alle)} bestanden")
    return 0 if gut == len(alle) else 1


if __name__ == "__main__":
    sys.exit(main())
