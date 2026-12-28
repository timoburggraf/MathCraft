# -*- coding: utf-8 -*-
"""Prüft die Update-Kette gegen einen wirklich laufenden Dienst.

Der Weg vom Knopf bis zur neuen APK hat viele Stellen, an denen es klemmen
kann: falsche Adresse, kein WLAN, Dienst aus, gleiche Fassung. Keine davon darf
die App umwerfen — sie muss in jedem Fall verständlich sagen, was los ist.

  .venv/bin/python build/update_test.py
"""
import json
import shutil
import socket
import tempfile
import sys
import time
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import testhilfe as T
from eltern_test import HttpsDienst

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "index.html"
DIST = ROOT / "dist"
PORT = T.freier_port()            # eigener Port, damit ein echter Dienst nebenher laufen darf

RESULTS = []


def add(name, ok, info=""):
    RESULTS.append((name, bool(ok), info))


def frei(port):
    s = socket.socket()
    # Wie die Dienste selbst: sonst meldet ein Socket aus dem letzten Lauf, der
    # noch in TIME-WAIT haengt, den Port faelschlich als belegt.
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        s.bind(("127.0.0.1", port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def tablet_kanal():
    """?geraet=tablet in beiden Diensten — mit Wegwerf-Dateien, dist/ bleibt unberührt."""
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(ROOT / "tutor"))
    import server
    import updates

    with tempfile.TemporaryDirectory(prefix="mathcraft_kanal_") as tmp:
        d = Path(tmp) / "dist"
        d.mkdir()
        (d / "version.json").write_text(json.dumps({"versionCode": 1, "versionName": "h"}), "utf-8")
        (d / "MathCraft.apk").write_bytes(b"HANDY")
        app = server.build_app({"TESTING": True, "MC_STATE_HOME": str(Path(tmp) / "privat"),
                                "MATHCRAFT_PARENT_PASSWORD": "synthetic-parent-password-only-tests",
                                "MATHCRAFT_SESSION_KEY": "synthetic-session-signing-key-only-tests",
                                "MATHCRAFT_DEVICE_KEY": "synthetic-device-root-key-only-tests"})
        with patch.multiple(server, VERSION=d / "version.json", APK=d / "MathCraft.apk",
                            VERSION_TABLET=d / "version-tablet.json", APK_TABLET=d / "MathCraft-Tablet.apk"), \
             patch.object(updates, "ROOT", Path(tmp)):
            for dienst, c in (("Privater Dienst", app.test_client()), ("Update-Dienst", updates.app.test_client())):
                (d / "version-tablet.json").unlink(missing_ok=True)
                (d / "MathCraft-Tablet.apk").unlink(missing_ok=True)
                a, b = c.get("/version?geraet=tablet"), c.get("/app.apk?geraet=tablet")
                add(f"{dienst}: ohne Tablet-Datei 404, nie die Handy-APK",
                    a.status_code == 404 and b.status_code == 404 and b.data != b"HANDY",
                    f"{a.status_code}/{b.status_code}")
                (d / "version-tablet.json").write_text(json.dumps({"versionCode": 2, "versionName": "t"}), "utf-8")
                (d / "MathCraft-Tablet.apk").write_bytes(b"TABLET-APK")
                info = c.get("/version?geraet=tablet").get_json()
                add(f"{dienst}: Tablet bekommt seine Fassung",
                    info == {"versionCode": 2, "versionName": "t", "size": 10, "apk": "/app.apk?geraet=tablet"},
                    str(info))
                r = c.get(info["apk"])
                add(f"{dienst}: Tablet-APK unter eigenem Namen",
                    r.data == b"TABLET-APK" and "MathCraft-Tablet.apk" in r.headers.get("Content-Disposition", ""))
                r.close()
                for zusatz in ("", "?geraet=handy", "?geraet=quatsch"):
                    info = c.get("/version" + zusatz).get_json()
                    r = c.get("/app.apk" + zusatz)
                    add(f"{dienst}: {zusatz or 'ohne Angabe'} bleibt das Handy",
                        info["versionCode"] == 1 and info["apk"] == "/app.apk" and r.data == b"HANDY"
                        and "MathCraft.apk" in r.headers.get("Content-Disposition", ""))
                    r.close()
                # Fassungen bis 1.27 nennen ihr Gerät nicht: Dann entscheidet die Browser-Kennung.
                ua = "Mozilla/5.0 (Linux; Android 15; Muster) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 %sSafari/537.36"
                for wort, soll in (("", 2), ("Mobile ", 1)):
                    kopf = {"User-Agent": ua % wort}
                    r = c.get("/app.apk", headers=kopf)
                    add(f"{dienst}: alte Fassung, {'Handy' if wort else 'Tablet'} an der Kennung erkannt",
                        c.get("/version", headers=kopf).get_json()["versionCode"] == soll
                        and r.data == (b"HANDY" if wort else b"TABLET-APK"))
                    r.close()


def main():
    from playwright.sync_api import sync_playwright

    if not frei(PORT):
        sys.exit(f"Port {PORT} ist belegt")

    # --- Testaufbau: eine Fassung, die neuer ist als die gebaute -------------
    DIST.mkdir(exist_ok=True)
    version_datei = DIST / "version.json"
    apk_datei = DIST / "MathCraft.apk"
    sicherung = None
    if version_datei.exists():
        sicherung = version_datei.read_text("utf-8")
    apk_ersatz = not apk_datei.exists()
    if apk_ersatz:
        apk_datei.write_bytes(b"PK\x03\x04 Platzhalter fuer den Test")

    version_datei.write_text(json.dumps({
        "versionCode": 999, "versionName": "9.9",
        "notes": "Neue Knobelaufgaben und ein schnelleres Ziffernfeld.",
        "date": "2026-07-27"}, ensure_ascii=False), "utf-8")

    # Seit der Sicherheitsumstellung spricht die App den Heim-Dienst nur noch
    # über HTTPS an (serverUrl() macht aus jeder Adresse https://). Der Test
    # nimmt darum denselben HTTPS-Testdienst wie eltern_test.py: localhost,
    # Dummy-Geheimnisse, Wegwerf-Zertifikat.
    tele = Path(tempfile.mkdtemp(prefix="mathcraft_update_"))
    dienst = HttpsDienst(PORT, tele)

    try:
        tablet_kanal()
        add("Dienst startet", dienst.start())

        # Der WebView läuft unter https://localhost und der Dienst spricht
        # HTTPS: Gemischte Inhalte braucht es nicht, und sie bleiben verboten.
        cfg = json.loads((ROOT / "capacitor.config.json").read_text("utf-8"))
        schema = (cfg.get("server") or {}).get("androidScheme", "https")
        gemischt = (cfg.get("android") or {}).get("allowMixedContent", False)
        add("Der WebView läuft unter HTTPS und erlaubt keine gemischten Inhalte",
            schema == "https" and not gemischt,
            f"androidScheme={schema}, allowMixedContent={gemischt}")

        r = dienst.anfrage("GET", "/version", cookies=False)
        info = r.json()
        add("Dienst nennt die bereitstehende Fassung",
            info["versionCode"] == 999 and info["size"] > 0, f'Nr. {info["versionCode"]}')

        r = dienst.anfrage("GET", "/app.apk", cookies=False)
        kopf = r.header.get("Content-Type", "")
        add("APK wird zum Herunterladen angeboten",
            "android.package-archive" in kopf and len(r.body) > 0, kopf)

        with sync_playwright() as pw:
            b = pw.chromium.launch()
            page = b.new_context(viewport={"width": 393, "height": 873},
                                 ignore_https_errors=True).new_page()
            errs = []
            page.on("pageerror", lambda e: errs.append(str(e)))
            T.ohne_dienst(page)
            page.goto(APP.as_uri())
            page.wait_for_timeout(400)

            # --- Fall 1: Es gibt etwas Neues ---------------------------------
            page.evaluate(f"""async () => {{
              S.server = '127.0.0.1:{PORT}'; MEINE = {{code: 3, name: '1.3'}};
              save(); go('settings'); await checkUpdate();
            }}""")
            page.wait_for_timeout(400)
            gefunden = page.evaluate("() => UPD.info && UPD.info.versionCode")
            add("App erkennt eine neuere Fassung", gefunden == 999, f"gefunden: {gefunden}")
            add("Neuerungen stehen auf dem Bildschirm",
                page.locator("text=Knobelaufgaben").count() > 0)
            add("Der Knopf zum Herunterladen erscheint",
                page.locator("text=Herunterladen").count() > 0)
            add("Der Hinweis auf den Fortschritt fehlt nicht",
                page.locator("text=Fortschritt bleibt erhalten").count() > 0)

            # --- Fall 2: Schon aktuell ---------------------------------------
            page.evaluate("""async () => {
              MEINE = {code: 999, name: '9.9'}; UPD = {stand:'', info:null, laeuft:false};
              await checkUpdate();
            }""")
            page.wait_for_timeout(300)
            add("Bei gleicher Fassung meldet die App Entwarnung",
                "neueste" in page.evaluate("() => UPD.stand"),
                page.evaluate("() => UPD.stand"))
            add("Kein Download-Knopf, wenn nichts neu ist",
                page.locator("text=Herunterladen und aktualisieren").count() == 0)

            # --- Fall 3: Falsche Adresse -------------------------------------
            page.evaluate("""async () => {
              S.server = '127.0.0.1:1'; UPD = {stand:'', info:null, laeuft:false};
              save(); await checkUpdate();
            }""")
            page.wait_for_timeout(7000)     # der Abbruch greift nach 6 Sekunden
            stand = page.evaluate("() => UPD.stand")
            add("Falsche Adresse wird verständlich gemeldet",
                bool(stand) and "WLAN" in stand or "Kontakt" in stand, stand[:60])
            add("Die App läuft danach weiter",
                page.evaluate("() => !!document.querySelector('.card')"))

            # --- Fall 4: Gar keine Adresse -----------------------------------
            page.evaluate("""async () => {
              S.server = ''; UPD = {stand:'', info:null, laeuft:false};
              save(); await checkUpdate();
            }""")
            page.wait_for_timeout(300)
            add("Ohne Adresse kommt eine Aufforderung",
                "Adresse" in page.evaluate("() => UPD.stand"),
                page.evaluate("() => UPD.stand")[:50])

            # --- Fall 5: Eingetragene Adresse überlebt einen Neustart --------
            page.evaluate("""() => { S.server = '192.168.0.99:8792'; save(); }""")
            page.reload()
            page.wait_for_timeout(400)
            add("Eingetragene Adresse bleibt gespeichert",
                page.evaluate("() => S.server") == "192.168.0.99:8792",
                page.evaluate("() => S.server"))

            # --- Fall 6: Beim Öffnen sucht die App von selbst ----------------
            # Die Adresse in den Speicher legen und neu laden: Was danach ohne
            # jeden Tastendruck passiert, ist genau das, was beim Start passiert.
            page.evaluate(f"""() => {{
              const s = JSON.parse(localStorage.getItem('mathcraft_v1') || '{{}}');
              s.v = 1; s.server = '127.0.0.1:{PORT}';
              localStorage.setItem('mathcraft_v1', JSON.stringify(s));
            }}""")
            page.reload()
            page.wait_for_timeout(2500)          # keine Eingabe, nur warten
            selbst = page.evaluate("""() => ({
              gefunden: !!(UPD.info && UPD.info.versionCode),
              code: UPD.info ? UPD.info.versionCode : 0,
              ansicht: view.name,
              knopf: !!document.querySelector('.btn.wide')
            })""")
            add("Beim Öffnen sucht die App ohne Zutun nach einer neuen Fassung",
                selbst["gefunden"], f'gefunden: Nr. {selbst["code"]}')
            add("Sie bleibt dabei auf dem Startbildschirm",
                selbst["ansicht"] == "home", selbst["ansicht"])
            add("Auf dem Startbildschirm steht der Hinweis",
                page.locator("text=ist da").count() > 0)

            # --- Fall 7: Und schweigt, wenn der Rechner aus ist --------------
            page.evaluate("""() => {
              const s = JSON.parse(localStorage.getItem('mathcraft_v1') || '{}');
              s.v = 1; s.server = '127.0.0.1:1';
              localStorage.setItem('mathcraft_v1', JSON.stringify(s));
            }""")
            page.reload()
            page.wait_for_timeout(7000)          # der Abbruch greift nach 6 s
            sichtbar = page.locator("#app").inner_text()
            add("Ist der Rechner aus, bekommt das Kind davon nichts mit",
                not any(w in sichtbar for w in
                        ("Kontakt", "antwortet nicht", "Fehler", "ist da")),
                sichtbar[:60].replace("\n", " "))
            add("Die App läuft trotzdem normal weiter",
                page.evaluate("() => !!document.querySelector('.hero')"))

            add("keine JS-Fehler", not errs, errs[0][:70] if errs else "")
            b.close()
    finally:
        dienst.stop()
        shutil.rmtree(tele, ignore_errors=True)
        if sicherung is not None:
            version_datei.write_text(sicherung, "utf-8")
        else:
            version_datei.unlink(missing_ok=True)
        if apk_ersatz:
            apk_datei.unlink(missing_ok=True)

    fails = [r for r in RESULTS if not r[1]]
    for name, ok, info in RESULTS:
        print(f'{"✅" if ok else "❌"} {name}' + (f"   ({info})" if info else ""))
    print(f"\n{len(RESULTS)-len(fails)}/{len(RESULTS)} bestanden")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
