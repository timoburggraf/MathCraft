# -*- coding: utf-8 -*-
"""Prüft die echte Tablet-App im Emulator — vor allem, was der Browser nicht kann:
die Schrifterkennung und das Leben der App (Neustart, Querformat, Flugmodus).

Nur für die Probefassung (eigene Kennung, spricht nie mit dem Heim-Dienst):
  MC_PROBE=1 .venv/bin/python build/build.py
  mkdir -p www android/app/src/tablet/assets/public && cp index.html www/
  cp index-tablet.html android/app/src/tablet/assets/public/index.html
  npx cap sync android && (cd android && ./gradlew assembleTabletDebug -Pprobe)
  .venv/bin/python build/android_test.py <apk> [--fotos ORDNER]

Angesprochen wird ausschließlich ein Emulator, nie ein angeschlossenes Gerät.
"""
import json, os, random, re, subprocess, sys, time, urllib.request
from pathlib import Path
import websocket

ADB = str(Path(os.environ.get("ANDROID_HOME", Path.home() / "Android" / "Sdk")) / "platform-tools" / "adb")
PKG = "de.burggraf.mathcraft.probe"
SERIE = next((z.split()[0] for z in subprocess.run([ADB, "devices"], capture_output=True, text=True).stdout.splitlines()
              if z.startswith("emulator-") and z.endswith("device")), None)
FOTOS = Path(sys.argv[sys.argv.index("--fotos") + 1]) if "--fotos" in sys.argv else None
ok = fehl = 0


def t(name, gut, info=""):
    global ok, fehl
    ok, fehl = ok + bool(gut), fehl + (not gut)
    print("  ✓" if gut else "  ✗", name, "" if gut else f"→ {str(info)[:500]}", flush=True)


def adb(*a):
    return subprocess.run([ADB, "-s", SERIE, *a], capture_output=True, text=True, timeout=90).stdout.strip()


class Seite:
    """Die WebView über ihre Debugbrücke."""
    def __init__(self):
        for _ in range(40):
            pid = adb("shell", "pidof", PKG)
            if pid and f"webview_devtools_remote_{pid}" in adb("shell", "cat", "/proc/net/unix"):
                adb("forward", "tcp:9333", f"localabstract:webview_devtools_remote_{pid}")
                try:
                    ziele = json.load(urllib.request.urlopen("http://localhost:9333/json/list", timeout=5))
                    url = next(z["webSocketDebuggerUrl"] for z in ziele if z["type"] == "page")
                    self.ws, self.n = websocket.create_connection(url, timeout=60, suppress_origin=True), 0
                    if self.js("return typeof SESS !== 'undefined' && !!document.querySelector('#app').innerHTML"): return
                except Exception: pass
            time.sleep(1)
        sys.exit("Die App antwortet nicht")

    def js(self, ausdruck):
        self.n += 1
        self.ws.send(json.dumps({"id": self.n, "method": "Runtime.evaluate", "params": {
            "expression": f"(async () => {{ {ausdruck} }})()", "awaitPromise": True, "returnByValue": True, "userGesture": True}}))
        while True:
            m = json.loads(self.ws.recv())
            if m.get("id") == self.n:
                if "exceptionDetails" in m["result"]: raise RuntimeError(str(m["result"]["exceptionDetails"])[:500])
                return m["result"]["result"].get("value")


def start():
    adb("shell", "am", "force-stop", PKG)
    adb("shell", "am", "start", "-W", "-n", f"{PKG}/de.burggraf.mathcraft.MainActivity")
    return Seite()


def foto(name):
    if FOTOS:
        FOTOS.mkdir(parents=True, exist_ok=True)
        with open(FOTOS / f"{name}.png", "wb") as f:
            subprocess.run([ADB, "-s", SERIE, "exec-out", "screencap", "-p"], stdout=f, timeout=60)


# Ziffern als Linienzüge im Feld 0..1, wie Kinder sie in Deutschland schreiben.
def bogen(cx, cy, rx, ry, a, b, n=16):
    import math
    return [(cx + rx * math.cos(math.radians(a + (b - a) * i / n)), cy + ry * math.sin(math.radians(a + (b - a) * i / n))) for i in range(n + 1)]


ZIFFER = {
    "0": [bogen(.5, .5, .32, .48, -90, -450, 26)],
    "1": [[(.25, .3), (.6, .02), (.6, .98)]],
    "2": [bogen(.5, .27, .32, .26, -170, 30) + [(.2, .97), (.85, .97)]],
    "3": [bogen(.45, .26, .3, .24, -150, 90) + bogen(.45, .74, .34, .25, -90, 150)],
    "4": [[(.55, .02), (.12, .65), (.88, .65)], [(.65, .4), (.65, .98)]],
    "5": [[(.8, .03), (.3, .03), (.25, .45)] + bogen(.48, .68, .32, .29, -130, 140)],
    "6": [[(.7, .03), (.4, .3), (.22, .6)] + bogen(.5, .72, .28, .25, 180, -180, 22)],
    "7": [[(.15, .03), (.85, .03), (.4, .98)], [(.35, .5), (.75, .5)]],
    "8": [bogen(.5, .26, .24, .23, 90, -270, 20) + bogen(.5, .74, .3, .25, -90, 270, 20)],
    "9": [bogen(.5, .28, .27, .25, 0, -360, 20) + [(.77, .3), (.72, .7), (.5, .98)]],
}


def striche(zahl, wuerfel, hoehe=150, zittern=.02):
    """Schreibt eine Zahl leicht zittrig ins Antwortfeld."""
    aus, uhr, x0 = [], 1000, 30
    for z in str(zahl):
        for linie in ZIFFER[z]:
            s = []
            for (x, y), (x2, y2) in zip(linie, linie[1:] + linie[-1:]):
                for k in range(3):
                    uhr += 9
                    s.append([x0 + (x + (x2 - x) * k / 3 + wuerfel.gauss(0, zittern / 2)) * hoehe * .62,
                              150 + (y + (y2 - y) * k / 3 + wuerfel.gauss(0, zittern / 2)) * hoehe, uhr])
            aus.append(s); uhr += 160
        x0 += hoehe * .72
    return aus


def main():
    if not SERIE: sys.exit("Kein Emulator gestartet")
    adb("wait-for-device")
    for _ in range(60):
        if adb("shell", "getprop", "sys.boot_completed") == "1": break
        time.sleep(1)
    apk = next((a for a in sys.argv[1:] if a.endswith(".apk")), None)
    if apk:
        adb("uninstall", PKG)                      # nur die Probefassung im Emulator
        t("Probefassung installiert", "Success" in adb("install", "-r", apk))
    s = start()
    e = s.js("return {n:NATIVE, tab:TABLET, probe:BUILD.probe, server:S.server || BUILD.server, w:innerWidth, h:innerHeight, stift:!!STIFT.p}")
    t("Tablet-Fassung, Querformat, mit Stift-Modul", e["n"] and e["tab"] and e["w"] > e["h"] and e["stift"], e)
    t("Probefassung kennt keinen Heim-Dienst", e["probe"] and not e["server"], e)
    s.js("S.avatar.getauft = true; S.avatar.name = 'Kiko'; S.profile.name = 'Alex'; S.settings.sound = S.settings.speech = false; save(); go('home');")
    for _ in range(90):
        stand = s.js("if(STIFT.stand === 'fehlt') stiftLaden(); return STIFT.stand")
        if stand == "bereit": break
        time.sleep(1)
    t("Schrifterkennung geladen", stand == "bereit", stand)
    foto("app_home")

    w = random.Random(28)
    zahlen = [str(i) for i in range(10)] + [str(w.randint(10, 99)) for _ in range(14)] + [str(w.randint(100, 999)) for _ in range(8)]
    richtig = unsicher = 0; falsch = []
    for z in zahlen:
        r = s.js(f"const e = await STIFT.p.lesen({{striche:{json.dumps(striche(z, w))}, breite:336, hoehe:520}}); return {{g:tGelesen(e), e}}")
        if r["g"]["sicher"] and r["g"]["zahl"] == z: richtig += 1
        elif r["g"]["sicher"]: falsch.append((z, r))
        else: unsicher += 1; print("     unsicher:", z, r["e"]["deutsch"][:3], r["e"]["englisch"][:3])
    t(f"{len(zahlen)} geschriebene Zahlen: {richtig} sicher gelesen, {unsicher} nachgefragt, keine verwechselt", not falsch and richtig >= .8 * len(zahlen), falsch)

    probe = """const u = DATA.units[0]; beginSession({kind:'unit', unitId:u.id, title:'Probe', tasks:[{type:'zahl', q:'Was ergibt 7 + 7?', a:14, hint:'Verdopple die Sieben.', skill:u.skill, src:u.id, idx:0}]});
      TS.antwort.striche = %s; tMalen('antwort'); await tLesen(); const gelesen = document.getElementById('tlies').innerText; await tPruefen(); return {gelesen, fertig:SESS.answered, ok:SESS.lastOk};"""
    for zahl, soll in (("14", True), ("13", False), ("41", False)):
        r = s.js(probe % json.dumps(striche(zahl, w)))
        t(f"{zahl} geschrieben: {'richtig' if soll else 'nicht richtig'}", r["fertig"] and r["ok"] is soll and zahl in r["gelesen"], r)
        foto(f"app_{zahl}")

    # Echte Berührung über das Betriebssystem, nicht über JavaScript
    s.js("const u = DATA.units[0]; beginSession({kind:'unit', unitId:u.id, title:'Probe', tasks:[{type:'zahl', q:'Was ist 3 − 2?', a:1, skill:u.skill, src:u.id, idx:0}]}); return 1")
    r = s.js("const r = document.getElementById('tcanvas').getBoundingClientRect(), d = devicePixelRatio, oben = (screen.height - innerHeight); return {x:(r.left + r.width/2)*d, y:(r.top + r.height*.3)*d, y2:(r.top + r.height*.7)*d}")
    adb("shell", "input", "swipe", *(str(int(v)) for v in (r["x"], r["y"], r["x"], r["y2"], 350))); time.sleep(1.5)
    r = s.js("return {n:TS.antwort.striche.length, text:document.getElementById('tlies').innerText}")
    t("Echte Berührung wird Tinte und gelesen", r["n"] == 1 and "1" in r["text"], r)

    s.js("S.profile.xp = 1234; S.zeit.tage[tagKey(Date.now())] = 901; SESS = null; save(); go('home'); return 1")
    adb("shell", "cmd", "connectivity", "airplane-mode", "enable")
    time.sleep(6)          # die WebView schreibt den Speicher erst nach einigen Sekunden auf die Platte
    s = start()
    r = s.js("return {xp:S.profile.xp, k:konto().verdient, uhr:document.querySelector('.tuhr b').innerText}")
    t("Neustart im Flugmodus: Stand und Zeitkonto sind da", r == {"xp": 1234, "k": 30, "uhr": "15"}, r)
    for _ in range(20):
        stand = s.js("return STIFT.stand")
        if stand == "bereit": break
        time.sleep(1)
    t("Der Stift geht auch ohne Internet", stand == "bereit", stand)
    adb("shell", "cmd", "connectivity", "airplane-mode", "disable")
    s.js("go('map'); return 1"); adb("shell", "input", "keyevent", "KEYCODE_BACK"); time.sleep(1)
    t("Zurück führt nach Heute", s.js("return view.name") == "home")
    print(f"\n{ok}/{ok + fehl} bestanden")
    return 1 if fehl else 0


if __name__ == "__main__":
    sys.exit(main())
