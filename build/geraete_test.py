# -*- coding: utf-8 -*-
"""Zwei Geräte, ein Lernstand: Handy und Tablet gegen einen wirklich laufenden Dienst.

Wie Erik es erlebt: Sein Handy hat schon Fortschritt, das Tablet kommt neu dazu und
soll ihn zeigen; danach üben beide — auch ohne WLAN — und nach dem Abgleich zeigen
beide dasselbe, ohne dass XP doppelt zählen oder Gemeistertes verloren geht.
Der Würfelfuchs-Name bleibt auf dem Gerät (Z1).

  .venv/bin/python build/geraete_test.py
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import testhilfe as T
from eltern_test import HttpsDienst
from sync_test import frei, adresse

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "index.html"
PORT = T.freier_port()
KEIN_DIENST = "127.0.0.1:1"
R = []


def pruefe(ok, name, info=""):
    R.append(bool(ok))
    print(f"  {'✓' if ok else '✗'} {name}" + (f"  [{info}]" if info and not ok else ""))


def stand(p):
    return p.evaluate("""() => ({xp:S.profile.xp, packs:S.stats.packs, answers:S.stats.answers,
      correct:S.stats.correct, n:Object.keys(S.skills).length,
      l:Object.fromEntries(Object.entries(S.skills).map(([k,v]) => [k, v.l])),
      stars:Object.fromEntries(Object.entries(S.units).map(([k,v]) => [k, v.stars])),
      badges:S.profile.badges.slice().sort(), fuchs:S.avatar.name, geraete:S.sync.geraete,
      zuletzt:S.sync.zuletzt, hinweis:STAND.stand, nameFehlt:STAND.nameFehlt})""")


def abgleich(p):
    p.evaluate("async () => { await syncStand(true); }")
    p.wait_for_timeout(200)


def ueben(p, ab, n, xp, level=1, stars=1):
    """n Fertigkeiten ab Position ab üben (wie grade(): l, d, t, Zähler), plus XP und ein Paket."""
    p.evaluate(f"""() => {{
      const jetzt = Date.now();
      SKILLS.slice({ab}, {ab + n}).forEach(s => {{
        const x = S.skills[s.id] || (S.skills[s.id] = {{l:0, d:0, c:0, w:0, h:[]}});
        x.l = Math.max(x.l, {level}); x.c += 1; x.h = x.h.concat(1).slice(-12);
        x.d = jetzt + DAY; x.t = jetzt;
      }});
      const u = DATA.units[{ab}];
      S.units[u.id] = Object.assign({{stars:0, plays:0, sofort:0, pausiertBis:0, rev:""}}, S.units[u.id] || {{}});
      S.units[u.id].stars = Math.max(S.units[u.id].stars, {stars}); S.units[u.id].plays += 1;
      S.profile.xp += {xp}; S.stats.packs += 1; S.stats.answers += {n}; S.stats.correct += {n};
      save();
    }}""")


def geraet(b, dienst, name, app=APP):
    p = b.new_context(viewport={"width": 1280, "height": 800}, ignore_https_errors=True).new_page()
    fehler = []
    p.on("pageerror", lambda e: fehler.append(str(e)))
    T.ohne_dienst(p)
    p.goto(app.as_uri())
    p.wait_for_timeout(400)
    p.evaluate(f"() => {{ S = freshState(); S.profile.name = {name!r}; S.avatar.name = 'Flinki'; "
               "S.avatar.getauft = true; save(); go('home'); }")
    dev = p.evaluate("() => S.dev")
    p.evaluate("""([dev, key]) => { AUTH = {dev, key, server:'', expires:Math.floor(Date.now()/1000)+3600,
                   loaded:true, note:''}; }""", [dev, dienst.koppeln(dev)])
    adresse(p, f"127.0.0.1:{PORT}")
    return p, fehler


def main():
    from playwright.sync_api import sync_playwright
    if not APP.exists():
        sys.exit("index.html fehlt — zuerst build/build.py laufen lassen.")
    if not frei(PORT):
        sys.exit(f"Port {PORT} ist belegt")
    tele = Path(tempfile.mkdtemp(prefix="mathcraft_geraete_"))
    dienst = HttpsDienst(PORT, tele)
    try:
        pruefe(dienst.start(), "Dienst startet")
        pruefe(dienst.anmelden(), "Elternanmeldung")
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            handy, f1 = geraet(b, dienst, "Erik")
            tablet, f2 = geraet(b, dienst, "erik ", APP.with_name("index-tablet.html"))      # Groß/Klein und Leerzeichen egal
            fremd, f3 = geraet(b, dienst, "Tester")

            print("1 Handy mit Lernstand zuerst (wie Fassung 1.26: Fertigkeiten ohne Zeitstempel)")
            ueben(handy, 0, 20, 900, level=4, stars=3)
            handy.evaluate("() => { Object.values(S.skills).forEach(x => delete x.t); "
                           "S.profile.badges = ['first','five']; save(); }")
            abgleich(handy)
            h = stand(handy)
            pruefe(h["zuletzt"] > 0, "Handy hat abgeglichen", h["hinweis"])
            pruefe(h["xp"] == 900, "Handy behält seine XP", h["xp"])

            print("2 Tablet kommt neu dazu und hat vorher schon ohne WLAN geübt")
            ueben(tablet, 0, 5, 40, level=1, stars=1)          # dieselben Fertigkeiten, schwächer
            abgleich(tablet)
            t = stand(tablet)
            pruefe(t["xp"] == 940, "Tablet: Handy-XP + eigene XP", t["xp"])
            pruefe(t["n"] == 20, "Tablet hat alle Fertigkeiten", t["n"])
            # Genau die fünf, die beide Geräte geübt haben (die Antwort des Dienstes ist alphabetisch sortiert,
            # „die erste“ Fertigkeit wäre meist keine davon).
            doppelt = tablet.evaluate("() => SKILLS.slice(0, 5).map(s => s.id)")
            stufen = [t["l"].get(k) for k in doppelt]
            pruefe(stufen == [4] * 5, "Gemeisterte Stufe bleibt (Erstabgleich: höhere gewinnt)", stufen)
            st = [t["stars"].get(k) for k in tablet.evaluate("() => [DATA.units[0].id]")]
            pruefe(st == [3], "3 Sterne vom Handy bleiben trotz 1 Stern am Tablet", st)
            pruefe(t["badges"] == ["first", "five"], "Abzeichen da", t["badges"])
            pruefe(t["fuchs"] == "Flinki", "Würfelfuchs-Name bleibt lokal")
            pruefe(t["geraete"] == 2, "zwei Geräte im Abgleich", t["geraete"])

            print("3 Handy holt sich den Stand des Tablets")
            abgleich(handy)
            h = stand(handy)
            pruefe(h["xp"] == 940, "Handy sieht die Tablet-XP", h["xp"])
            pruefe(h["l"] == t["l"] and h["stars"] == t["stars"], "Handy und Tablet zeigen dasselbe")

            print("4 Beide üben ohne WLAN, dann Abgleich")
            adresse(handy, KEIN_DIENST); adresse(tablet, KEIN_DIENST)
            ueben(handy, 30, 3, 70, level=2)
            ueben(tablet, 40, 4, 55, level=2)
            abgleich(handy); abgleich(tablet)                  # scheitert still, nichts geht verloren
            pruefe(stand(handy)["xp"] == 1010 and stand(tablet)["xp"] == 995, "offline bleibt alles lokal")
            adresse(handy, f"127.0.0.1:{PORT}"); adresse(tablet, f"127.0.0.1:{PORT}")
            abgleich(handy); abgleich(tablet); abgleich(handy)
            h, t = stand(handy), stand(tablet)
            pruefe(h["xp"] == t["xp"] == 940 + 70 + 55, "XP addiert, nie doppelt", f"{h['xp']} / {t['xp']}")
            pruefe(h["n"] == t["n"] == 27, "neue Fertigkeiten von beiden Seiten", f"{h['n']} / {t['n']}")
            pruefe(h["packs"] == t["packs"], "Paketzähler gleich", f"{h['packs']} / {t['packs']}")

            print("5 Mehrfacher Abgleich ändert nichts")
            for _ in range(3):
                abgleich(handy); abgleich(tablet)
            pruefe(stand(handy)["xp"] == stand(tablet)["xp"] == 1065, "stabil nach Wiederholung")

            print("6 Andere Spielergruppe bleibt getrennt")
            abgleich(fremd)
            pruefe(stand(fremd)["xp"] == 0, "„Tester“ sieht nichts von Erik", stand(fremd)["xp"])

            print("7 Ohne Spielernamen kein Abgleich, aber ein Hinweis")
            fremd.evaluate("() => { S.profile.name = ''; save(); }")
            abgleich(fremd)
            pruefe(stand(fremd)["nameFehlt"], "Hinweis „Name fehlt“")

            print("7b Zeitkonto: Handy, Tablet und Elternseite zeigen dieselben Minuten")
            for p, sek in ((handy, 505), (tablet, 430)):       # zusammen 935 s = 15 volle Minuten
                p.evaluate("s => { S.zeit.tage[tagKey(Date.now())] = s; save(); }", sek)
            abgleich(handy); abgleich(tablet); abgleich(handy)
            k = [p.evaluate("() => [konto().min, konto().verdient]") for p in (handy, tablet)]
            seite = dienst.get("/eltern").text
            pruefe(k == [[15, 30], [15, 30]], "Handy und Tablet: 15 Minuten gelernt, 30 verdient", k)
            pruefe("heute <b>15 Minuten</b> gelernt, <b>30 Minuten</b>" in seite, "Elternseite: dieselben Minuten")

            print("8 Tablet-Ansicht: Einstellungen zeigen den Abgleich")
            tablet.evaluate("() => go('settings')")
            tablet.wait_for_timeout(300)
            txt = tablet.inner_text("body").lower()
            pruefe("gemeinsamer lernstand" in txt and "2 geräte" in txt, "Karte „Gemeinsamer Lernstand“")

            pruefe(not (f1 or f2 or f3), "keine JS-Fehler", (f1 + f2 + f3)[:2])
            b.close()
    finally:
        dienst.stop()
    print(f"\n{sum(R)}/{len(R)} Prüfungen bestanden")
    sys.exit(0 if all(R) else 1)


if __name__ == "__main__":
    main()
