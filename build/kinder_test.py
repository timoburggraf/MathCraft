# -*- coding: utf-8 -*-
"""Zwei Kinder, getrennte Spielstände — auch auf einem gemeinsamen Gerät.

Bedient wird die Karte „Wer spielt?“ wie von Hand, gegen einen echten
Wegwerf-Dienst auf 127.0.0.1. Handy- und Tablet-Fassung laufen nebeneinander.
"""
import sys, tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "build"))
import geraete_test as G
import testhilfe as T
from eltern_test import HttpsDienst


def ablauf(fassung):
    from playwright.sync_api import sync_playwright
    aus = []
    t = lambda name, gut, info="": aus.append((f"{fassung}: {name}", bool(gut), "" if gut else str(info)[:300]))
    port = T.freier_port()
    G.PORT = port
    dienst = HttpsDienst(port, Path(tempfile.mkdtemp(prefix="mathcraft_kinder_")))
    app = ROOT / ("index.html" if fassung == "Handy" else "index-tablet.html")
    XP = "() => S.profile.xp"
    try:
        assert dienst.start() and dienst.anmelden()
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            alex, f1 = G.geraet(b, dienst, "Alex", app)
            zweit, f2 = G.geraet(b, dienst, "alex ", app)
            bea, f3 = G.geraet(b, dienst, "Bea", app)
            alex.set_default_timeout(6000)
            alex.evaluate("() => storeDeviceAccess()")
            G.ueben(alex, 0, 20, 900, level=4, stars=3); G.abgleich(alex)
            G.ueben(bea, 0, 2, 40, level=1, stars=1); G.abgleich(bea)
            alex.evaluate("() => { S.zeit.tage[tagKey(Date.now())] = 901; S.missionen[tagKey(Date.now())] = 3; save(); }")
            dev = alex.evaluate("() => S.dev"); vorher = alex.evaluate("() => JSON.stringify(S)")

            def nennen(p, name):
                p.evaluate("() => { kindHinweis = ''; go('settings'); }")
                p.fill("#kindname", name)
                t(f"Beim Tippen von „{name}“ ändert sich noch nichts", p.evaluate("() => S.profile.name") != name)
                p.click("#kindkarte button:has-text('Übernehmen')")

            # Der Fehler vom 28.12.2026: umbenannt ohne Rückfrage (wie Fassung 1.27/1.28)
            alex.evaluate("() => { S.profile.name = 'Bea'; save(); }"); G.abgleich(alex); G.abgleich(bea)
            t("Alex' Gerät unter dem Namen Bea: Beas Stand bleibt ihrer", bea.evaluate(XP) == 40 and G.stand(bea)["n"] == 2, G.stand(bea))
            alex.evaluate("() => go('settings')")
            t("Die App sagt, warum nicht abgeglichen wird", "Damit sich nichts vermischt" in alex.inner_text("#app"))
            alex.click("button:has-text('Wieder „Alex“ heißen')"); alex.wait_for_timeout(700)
            t("Zurück zum alten Namen: Abgleich geht wieder", alex.evaluate("() => S.profile.name === 'Alex' && !STAND.kind && S.sync.name === 'Alex'"))

            # Umbenennen auf einen Namen, den schon ein anderes Kind hat
            nennen(alex, "Bea"); alex.click("button:has-text('Nein, Alex heißt jetzt Bea')"); alex.wait_for_timeout(700); G.abgleich(bea)
            t("„Nein“ bei vergebenem Namen vermischt auch nichts", bea.evaluate(XP) == 40 and alex.evaluate("() => STAND.kind"), bea.evaluate(XP))
            alex.evaluate("() => { kindNameZurueck(); }"); alex.wait_for_timeout(700)

            # Abbrechen und Speicher voll
            nennen(alex, "Bea"); alex.click("button:has-text('Abbrechen')")
            t("Abbrechen ändert nichts", alex.evaluate("() => S.profile.name") == "Alex")
            nennen(alex, "Bea")
            alex.evaluate("() => { window._s = Storage.prototype.setItem; Storage.prototype.setItem = function(k, v){ if(k.includes('.kind.')) throw new Error('voll'); return _s.call(this, k, v); }; }")
            alex.click("button:has-text('ist ein anderes Kind')")
            t("Speicher voll: kein Wechsel, Stand unverändert", alex.evaluate("() => S.dev") == dev and alex.evaluate(XP) == 900
              and "unverändert" in alex.inner_text("#kindkarte"))
            alex.evaluate("() => { Storage.prototype.setItem = _s; }")

            # Bea spielt auf Alex' Gerät
            nennen(alex, "Bea")
            with alex.expect_navigation(): alex.click("button:has-text('ist ein anderes Kind')")
            alex.wait_for_timeout(400)
            r = alex.evaluate("() => ({n:S.profile.name, xp:S.profile.xp, dev:S.dev, min:konto().min, m:Object.keys(S.missionen).length, sk:Object.keys(S.skills).length, server:S.server})")
            t("Bea beginnt leer, mit eigener Kennung", r["n"] == "Bea" and r["xp"] == r["min"] == r["m"] == r["sk"] == 0 and r["dev"] != dev and r["server"], r)
            t("Bea tauft ihren eigenen Fuchs", alex.evaluate("() => gefTaufeOffen() && !S.avatar.name"))
            alex.evaluate("() => { S.avatar.name = 'Momo'; S.avatar.getauft = true; save(); render(); }")
            G.abgleich(alex)
            t("Ohne Verbindung durch die Eltern geht nichts hinaus", alex.evaluate(XP) == 0 and "Elternseite" in alex.evaluate("() => STAND.stand"))
            alex.evaluate("""async ([key, server]) => { await loadDeviceAccess(); AUTH = {...AUTH, dev:S.dev, key, server, expires:Math.floor(Date.now()/1000)+3600}; await storeDeviceAccess(); }""",
                          [dienst.koppeln(r["dev"]), f"https://127.0.0.1:{port}"])
            G.abgleich(alex)
            t("Verbunden kommt Beas eigener Stand", alex.evaluate(XP) == 40, alex.evaluate(XP))
            G.ueben(alex, 30, 3, 25, level=2); G.abgleich(alex); G.abgleich(bea); G.abgleich(zweit)
            t("Bea lernt hier, ihr eigenes Gerät sieht es", bea.evaluate(XP) == 65, bea.evaluate(XP))
            t("Alex' zweites Gerät sieht nur Alex", zweit.evaluate(XP) == 900 and G.stand(zweit)["n"] == 20, zweit.evaluate(XP))

            # Und zurück
            alex.evaluate("() => go('settings')")
            with alex.expect_navigation(): alex.click("button:has-text('Zu Alex wechseln')")
            alex.wait_for_timeout(400)
            alt, neu = __import__("json").loads(vorher), alex.evaluate("() => S")
            for u in list(alt["units"].values()) + list(neu["units"].values()): u.pop("rev")   # stempelt die App beim Start
            gleich = [k for k in ("dev", "skills", "units", "stats", "missionen", "wishesDone", "avatar", "settings", "log") if alt[k] != neu[k]]
            t("Alex ist vollständig wieder da", not gleich and neu["profile"]["xp"] == 900 and neu["zeit"]["tage"] == alt["zeit"]["tage"], gleich)
            G.abgleich(alex)          # trifft er auf den Abgleich beim Start, wiederholt ihn die App nach 5 s
            try: alex.wait_for_function("() => !STAND.stand && !STAND.laeuft && S.sync.zuletzt", timeout=9000)
            except Exception: pass
            t("Alex ist ohne neue Verbindung angeschlossen", alex.evaluate("() => STAND.stand") == "" and alex.evaluate(XP) == 900, alex.evaluate("() => STAND.stand"))
            nennen(alex, "bea")
            alex.wait_for_timeout(700)
            t("Den Namen eines Kindes von hier eintippen wechselt zu ihm", alex.evaluate("() => [S.profile.name, S.profile.xp]") == ["Bea", 65], alex.evaluate("() => [S.profile.name, S.profile.xp]"))
            alex.evaluate("d => kindWechsel(d)", dev); alex.wait_for_timeout(700)

            # Nur ein neuer Name
            nennen(alex, "Lexi"); alex.click("button:has-text('Nein, Alex heißt jetzt Lexi')"); alex.wait_for_timeout(700)
            G.ueben(alex, 40, 1, 10, level=1); G.abgleich(alex); G.abgleich(zweit)
            t("Umbenannt: derselbe Stand, beide Geräte gleich", alex.evaluate(XP) == zweit.evaluate(XP) == 910, [alex.evaluate(XP), zweit.evaluate(XP)])
            lexi, f4 = G.geraet(b, dienst, "Lexi", app); G.abgleich(lexi)
            t("Ein neues Gerät mit diesem Namen bekommt nicht Alex' Stand", lexi.evaluate(XP) == 0, lexi.evaluate(XP))
            t("Drei Stände im Dienst", len(list((dienst.zustand / "stand").glob("*.json"))) == 3)
            t("keine JS-Fehler", not (f1 + f2 + f3 + f4), (f1 + f2 + f3 + f4)[:2])
            b.close()
    except Exception as e:
        t("durchgelaufen", False, repr(e))
    finally:
        dienst.stop()
    return aus


def main():
    with ProcessPoolExecutor(2) as ex:
        alle = [x for r in ex.map(ablauf, ("Handy", "Tablet")) for x in r]
    for name, gut, info in alle:
        print("  ✓" if gut else "  ✗", name, "" if gut else f"→ {info}")
    gut = sum(x[1] for x in alle)
    print(f"\n{gut}/{len(alle)} bestanden")
    return 0 if gut == len(alle) else 1


if __name__ == "__main__":
    sys.exit(main())
