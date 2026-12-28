# -*- coding: utf-8 -*-
"""Prüft die Tablet-Fassung (index-tablet.html) im Querformat.

   Aufruf: .venv/bin/python build/build.py && .venv/bin/python build/tablet_test.py [--fotos ORDNER]

   Die Schrifterkennung gibt es nur auf dem Gerät. Hier steht ein Ersatz mit
   derselben Schnittstelle, der auf Kommando „liest" — geprüft wird, was die App
   daraus macht: Wann fragt sie nach, wann wertet sie, und verrät sie nichts."""
import contextlib, io, os, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from playwright.sync_api import sync_playwright

WURZEL = Path(__file__).resolve().parent.parent
SEITE = WURZEL / "index-tablet.html"
FOTOS = Path(sys.argv[sys.argv.index("--fotos") + 1]) if "--fotos" in sys.argv else None
GROESSEN = [(1280, 752), (1180, 700)]        # 11-Zoll-Tablet ohne Systemleisten; knapper Fall
ok = fehl = 0

def t(name, bedingung, info=""):
    global ok, fehl
    if bedingung: ok += 1; print("  ✓", name)
    else: fehl += 1; print("  ✗", name, "→", str(info)[:700])

ERSATZ = """
window.LIEST = {deutsch:["14"], englisch:["14"]}; window.GELESEN = [];
window.Capacitor = {Plugins:{Stift:{bereit:async () => ({bereit:true}), lesen:async o => { GELESEN.push(o); if(LIEST === "fehler") throw new Error("x"); return LIEST; }}}};
"""
FERTIG = """S.avatar.getauft = true; S.avatar.name = "Kiko"; S.profile.name = "Alex"; S.settings.speech = false; S.settings.sound = false; save();"""
MASS = """() => { const h = innerHeight, w = innerWidth, aus = [];
  document.querySelectorAll('#app button, #app h1, #app h2, #app p, #app .fb, #app .rueck, #app .blatt, #app .tkarte, #app svg, #app .disp').forEach(e => {
    if(e.closest('.tscroll')) return; const r = e.getBoundingClientRect(); if(!r.width || !r.height) return;
    if(r.bottom > h + 1 || r.right > w + 1 || r.top < -1 || r.left < -1) aus.push((e.className.baseVal ?? e.className) + '/' + e.tagName + ' ' + Math.round(r.top) + '-' + Math.round(r.bottom)); });
  document.querySelectorAll('#app .tkarte, #app .tfrage, #app .unten, #app .tmission .in, #app .rueck, #app .tasten, #app .tlinks, #app .tpk button, #app .twack, #app .tkachel, #app li').forEach(e => {
    if(e.closest('.tscroll')) return;
    if(e.scrollHeight > e.clientHeight + 3 && e.clientHeight) aus.push('voll: ' + e.className + '/' + e.tagName + ' ' + e.scrollHeight + '>' + e.clientHeight);
    if(e.scrollWidth > e.clientWidth + 3 && e.clientWidth) aus.push('breit: ' + e.className + '/' + e.tagName + ' ' + e.scrollWidth + '>' + e.clientWidth); });
  return aus.slice(0, 6); }"""
# Alle Aufgaben nacheinander aufbauen, vor und nach der (falschen) Antwort messen.
ALLE = """async a => { const mass = eval('(' + a.mass + ')'), aus = [], klein = []; tEingabe = a.eingabe;
  const liste = a.dc ? DENKCHECK.aufgaben.map(x => ({id:x.id, t:x.task}))
    : DATA.units.flatMap(u => u.tasks.map((t, i) => ({id:u.id + '#' + i, t:Object.assign({}, t, {skill:u.skill, src:u.id, idx:i})})));
  for(const x of liste){ if(a.typen && !a.typen.includes(x.t.type)) continue;
    beginSession({kind:'unit', unitId:null, title:'Probe', intro:'Eine kleine Geschichte dazu.', tasks:[x.t]});
    for(const phase of ['frage', 'antwort']){
      if(phase === 'antwort'){ SESS.typed = '99'; if(x.t.type === 'mehrschritt') SESS.step = x.t.steps.length - 1; if(x.t.merken_ms) SESS.merkPhase = 'weg'; grade(false); }
      fitScreen();
      const m = mass(); if(m.length) aus.push(x.id + ' ' + x.t.type + ' ' + phase + ': ' + m.join(' | '));
      const f = document.querySelector('#fitwrap>div'), s = f && /scale\\(([\\d.]+)/.exec(f.style.transform); if(s) klein.push([+s[1], x.id + ' ' + x.t.type + '/' + (x.t.modus || '') + ' ' + phase]);
    } stopRoboterAnimation(); stopMerken(); }
  SESS = null; go('home'); klein.sort((p, q) => p[0] - q[0]);
  return {n:liste.length, zahl:aus.length, aus:aus.slice(0, 8), klein:klein.slice(0, 6), kleinZahl:klein.filter(k => k[0] < .8).length}; }"""

def seite(b, w=1280, h=752, stift=True, vorher=""):
    s = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1).new_page()
    s.fehler = []
    s.on("pageerror", lambda e: s.fehler.append(str(e)))
    s.add_init_script(ERSATZ if stift else "")
    s.goto(SEITE.as_uri()); s.wait_for_timeout(250)
    s.evaluate(FERTIG + vorher + "; render()"); s.wait_for_timeout(120)
    return s

def foto(s, name):
    if FOTOS: FOTOS.mkdir(parents=True, exist_ok=True); s.wait_for_timeout(120); s.screenshot(path=str(FOTOS / f"{name}.png"))

def strich(s, sel="#tcanvas", n=1):
    r = s.locator(sel).bounding_box()
    for i in range(n):
        x = r["x"] + r["width"] * (.3 + .2 * i)
        s.mouse.move(x, r["y"] + r["height"] * .35); s.mouse.down()
        s.mouse.move(x + 4, r["y"] + r["height"] * .5, steps=4); s.mouse.move(x, r["y"] + r["height"] * .65, steps=4); s.mouse.up()

ZAHL = """k => { const t = {type:'zahl', q:'Was ergibt 7 + 7?', a:14, hint:'Verdopple die Sieben.', skill:DATA.units[0].skill, src:DATA.units[0].id, idx:0};
  beginSession({kind:'unit', unitId:DATA.units[0].id, title:'Probe', intro:'', tasks:[Object.assign(t, k || {}), Object.assign({}, t)]}); }"""
def liest(s, de, en=None): s.evaluate("a => { LIEST = a; }", {"deutsch": de, "englisch": en if en is not None else de})
def stand(s): return s.evaluate("() => ({fertig:SESS.answered, ok:SESS.lastOk, meldung:(document.getElementById('tlies')||{}).innerText || '', w:S.stats.answers})")

GESPIELT = """DATA.units.slice(0, 45).forEach((u, i) => { S.units[u.id] = {stars:1 + i % 3, plays:1, sofort:0, pausiertBis:0, rev:u.rev || ''};
  S.skills[u.skill] = {l:1 + i % 5, d:Date.now() - 1000, c:4, w:1, h:[1,0,1,1]}; });
  S.profile.xp = 2400; S.profile.streak = 4; S.profile.lastDay = today() - 1; S.profile.badges = ['first','five'];
  const m0 = tagKey(Date.now()).slice(0, 8); ['01','02','03'].forEach(d => { if(m0 + d !== tagKey(Date.now())) S.missionen[m0 + d] = 7; }); S.missionen['2026-11-05'] = 7;
  S.missionen[tagKey(Date.now())] = 1; S.zeit.tage[tagKey(Date.now())] = 500; S.zeit.andere[tagKey(Date.now())] = 225;"""

def seiten(b, w, h):
    print("Seiten")
    for name, vorher in (("neu", ""), ("gespielt", GESPIELT)):
        s = seite(b, w, h, vorher=vorher)
        for v in ("home", "map", "ueben", "badges", "settings", "stats"):
            s.evaluate("v => go(v)", v); m = s.evaluate(MASS); t(f"{v} {name} {w}x{h} passt", not m, m)
            if w == 1280: foto(s, f"{name}_{v}")
        welten = s.evaluate("tWelten().map(w => [w.id, (w.faecher || [{id:''}]).map(f => f.id)])")
        m = []
        for wid, faecher in welten:
            for f in faecher:
                s.evaluate("a => { tWelt = a[0]; tFach = a[1]; go('map'); }", [wid, f]); m += s.evaluate(MASS)
        t(f"alle Karten {name} {w}x{h} passen", not m and len(welten) == 6, m or welten)
        if w == 1280: foto(s, f"{name}_rechnen")
        t("kein Fehler im Skript", not s.fehler, s.fehler)
    alle = s.evaluate("() => { const da = new Set(tWelten().flatMap(w => w.units.map(u => u.id))); return DATA.units.filter(u => !da.has(u.id)).map(u => u.id); }")
    t("Jedes Paket ist über die Karte erreichbar", not alle, alle)
    s.evaluate("S.settings.modus = 'v1'; tWelt = null; go('map')"); m = s.evaluate(MASS); t("klassische Karte passt", not m, m)
    s.evaluate("S.settings.modus = 'v2'")

def aufgaben(b, w, h, eingabe, dc):
    print(f"Aufgaben {w}x{h}, {eingabe}, {'Denk-Check' if dc else 'Pakete'}")
    s = seite(b, w, h)
    typen = None if eingabe == "stift" else ["zahl", "bildzahl", "mehrschritt"]
    r = s.evaluate(ALLE, {"mass": MASS, "eingabe": eingabe, "typen": typen, "dc": dc})
    t(f"{r['n']} Aufgaben: alles sichtbar", r["n"] > 100 and not r["zahl"], (r["zahl"], r["aus"]))
    if r["klein"]: print("     verkleinert:", r["kleinZahl"], "unter 80 %, am stärksten", r["klein"][:4])
    t("kein Fehler im Skript", not s.fehler, s.fehler)

def stift(b):
    print("Stift")
    s = seite(b); s.evaluate(ZAHL); liest(s, ["14", "1 4"]); strich(s, n=2)
    s.wait_for_timeout(1400); z = stand(s); t("„Ich lese 14“ steht da", "Ich lese" in z["meldung"] and "14" in z["meldung"] and not z["fertig"], z); foto(s, "stift_gelesen")
    g = s.evaluate("GELESEN.at(-1)"); t("Übergeben werden Striche mit Zeit und Blattgröße", len(g["striche"]) == 2 and len(g["striche"][0][0]) == 3 and g["breite"] > 250, g["breite"])
    s.click("#tpruef"); z = stand(s); t("14 zählt als richtig", z["fertig"] and z["ok"], z); foto(s, "stift_richtig")

    s = seite(b); s.evaluate(ZAHL); liest(s, ["13"]); strich(s); s.wait_for_timeout(1400); s.click("#tpruef"); z = stand(s)
    t("13 zählt nicht als richtig", z["fertig"] and not z["ok"], z); foto(s, "stift_falsch")
    t("Rückmeldung ist lieb und nennt die Lösung", "eins daneben" in s.inner_text(".rueck") and "14" in s.inner_text(".rueck"), s.inner_text(".rueck"))

    s = seite(b); s.evaluate(ZAHL); liest(s, ["14"], ["19"]); strich(s); s.wait_for_timeout(700)
    t("Beim Absetzen mitten in der Zahl kommt noch keine Nachfrage", stand(s)["meldung"].strip() == "" and s.evaluate("TS.antwort.striche.length") == 1, stand(s))
    s.wait_for_timeout(1100); s.click("#tpruef"); z = stand(s)
    t("Uneinige Lesarten: Nachfrage statt Wertung", not z["fertig"] and "deutlich" in z["meldung"] and z["w"] == 0, z); foto(s, "stift_unklar")
    strich(s); t("Danach beginnt die Zahl neu", s.evaluate("TS.antwort.striche.length") == 1)
    s.wait_for_timeout(1800); z = stand(s); t("Beim zweiten Mal werden die Tasten angeboten", "Tasten" in z["meldung"] and not z["fertig"], z)
    r = s.evaluate("""() => { const f = (d, e) => JSON.stringify(tGelesen({deutsch:d, englisch:e}));
      return {a:f(['l4'],['14']), b:f(['O'],['0']), c:f(['Haus'],['14']), d:f(['Haus'],['x']), e:f(['1.000'],['1000']), f:f([],['5'])}; }""")
    t("Ähnliche Zeichen gelten als Ziffern", r["a"] == '{"zahl":"14","sicher":true}' and r["b"] == '{"zahl":"0","sicher":true}' and r["e"] == '{"zahl":"1000","sicher":true}', r)
    t("Nur eine Lesart: nicht sicher; keine: nichts", '"sicher":false' in r["c"] and '"sicher":false' in r["f"] and r["d"] == '{"zahl":null,"sicher":false}', r)
    # Ob nachgefragt wird, darf nicht davon abhängen, ob eine Lesart stimmt.
    a = []
    for de, en in ((["14"], ["19"]), (["12"], ["19"])):
        s = seite(b); s.evaluate(ZAHL); liest(s, de, en); strich(s); s.wait_for_timeout(1800); a.append(s.evaluate("[TS.gelesen.sicher, !!TS.meldung]"))
    t("Die Nachfrage verrät die Lösung nicht", a[0] == a[1], a)

    s = seite(b); s.evaluate(ZAHL); liest(s, ["13"]); strich(s); s.click("#tpruef"); s.wait_for_timeout(100); z = stand(s)
    t("Zu schnell geprüft: erst zeigen, nicht werten", not z["fertig"] and "noch mal auf Prüfen" in z["meldung"], z)
    s.wait_for_timeout(800); s.click("#tpruef"); t("Beim zweiten Tippen wird gewertet", stand(s)["fertig"])

    s = seite(b); s.evaluate(ZAHL); s.click("#tpruef"); z = stand(s); t("Leeres Feld wird nicht gewertet", not z["fertig"] and z["w"] == 0, z)
    n = s.evaluate("GELESEN.length"); strich(s, "#tkaro", 3); s.wait_for_timeout(600)
    t("Karoblatt wird nie gelesen", s.evaluate("GELESEN.length") == n and s.evaluate("TS.karo.striche.length") == 3)
    s.click("text=Zurück"); t("Zurück nimmt den letzten Strich weg", s.evaluate("TS.karo.striche.length") == 2)
    s.evaluate("LIEST = 'fehler'"); strich(s); s.wait_for_timeout(600); t("Erkennung fällt aus: Hinweis auf die Tasten", "Tasten" in stand(s)["meldung"])
    s.evaluate("tEingabeWaehlen('tasten')"); t("Karoblatt bleibt beim Wechsel auf Tasten", s.evaluate("TS.karo.striche.length") == 2); foto(s, "tasten")
    for k in ("1", "4"): s.click(f".pad button:text-is('{k}')")
    s.click(".pad .act"); t("Tasten: 14 richtig", stand(s)["ok"])

    s = seite(b); s.evaluate("() => { const u = DATA.units.find(u => u.tasks.some(t => t.type === 'mehrschritt' && t.steps.length > 1)); const t = u.tasks.find(t => t.type === 'mehrschritt' && t.steps.length > 1); beginSession({kind:'unit', unitId:u.id, title:u.title, tasks:[Object.assign({}, t, {skill:u.skill})]}); }")
    w = s.evaluate("curTask().steps.map(x => String(x.a))"); strich(s, "#tkaro"); foto(s, "schritte")
    for i, a in enumerate(w):
        liest(s, [a]); strich(s); s.wait_for_timeout(1400); s.click("#tpruef")
        if i == 0: t("Nächster Schritt: Antwortfeld leer, Karoblatt bleibt", s.evaluate("TS.antwort.striche.length === 0 && TS.karo.striche.length === 1 && SESS.step === 1"))
    t("Alle Schritte richtig", stand(s)["ok"], stand(s))

    # Funde der Gegenprüfung vom 28.12.2026
    s = seite(b); s.evaluate(ZAHL); liest(s, ["13"]); strich(s); s.wait_for_function("!!TS.gelesen"); s.click("#tpruef"); z = stand(s)
    t("Prüfen im selben Moment wie die Anzeige wertet noch nicht", not z["fertig"] and "noch mal auf Prüfen" in z["meldung"], z)
    ZEIGER = """a => { const c = document.getElementById('tcanvas'), r = c.getBoundingClientRect();
      a.forEach(([typ, art, id, x, y]) => c.dispatchEvent(new PointerEvent('pointer' + typ, {pointerType:art, pointerId:id, clientX:r.left + x, clientY:r.top + y, bubbles:true, cancelable:true}))); }"""
    HAND, STIFT = [["down", "touch", 5, 200, 400], ["move", "touch", 5, 205, 404]], [["down", "pen", 9, 90, 100], ["move", "pen", 9, 92, 160], ["up", "pen", 9, 92, 220]]
    s = seite(b); s.evaluate(ZAHL); s.evaluate(ZEIGER, HAND + STIFT + [["up", "touch", 5, 205, 404]])
    r = s.evaluate("TS.antwort.striche.map(x => Math.round(x[0][0]))"); t("Hand liegt vor dem Stift auf: Nur der Stift schreibt", r == [90], r)
    s = seite(b); s.evaluate(ZAHL); s.evaluate(ZEIGER, STIFT + HAND + [["up", "touch", 5, 205, 404]])
    r = s.evaluate("TS.antwort.striche.length"); t("Hand nach dem Stift schreibt nicht", r == 1, r)
    s = seite(b); s.evaluate(ZAHL); s.evaluate(ZEIGER, HAND + [["cancel", "touch", 5, 205, 404]])
    t("Vom System abgebrochene Berührung hinterlässt nichts", s.evaluate("TS.antwort.striche.length") == 0)
    s = seite(b); s.evaluate(ZAHL); s.evaluate(ZEIGER, STIFT[:2]); s.evaluate("tPruefen()"); s.wait_for_timeout(200)
    t("Prüfen mitten im Strich tut nichts", s.evaluate("!TS.gelesen && !SESS.answered && !TS.bestaetigen"))
    s = seite(b); s.evaluate(ZAHL); s.evaluate("() => { const l = STIFT.p.lesen; STIFT.p.lesen = async o => { await new Promise(r => setTimeout(r, 500)); return l(o); }; }")
    strich(s); s.wait_for_timeout(600); s.evaluate("tEingabeWaehlen('tasten'); tEingabeWaehlen('stift')"); s.wait_for_timeout(800)
    t("Wechsel Stift, Tasten, Stift: kein altes Ergebnis im leeren Feld", s.evaluate("!TS.gelesen && !TS.antwort.striche.length"))
    s = seite(b); s.evaluate(ZAHL); liest(s, ["Haus"]); strich(s); s.wait_for_timeout(1900); strich(s)
    t("Nach „schreib größer“ beginnt die Zahl neu", s.evaluate("TS.antwort.striche.length") == 1)
    s = seite(b); s.evaluate(ZAHL); strich(s); s.evaluate("SESS = null; go('home')"); s.wait_for_timeout(700); t("Beenden gleich nach dem Schreiben: kein Skriptfehler", not s.fehler, s.fehler)

    s = seite(b, stift=False); s.evaluate(ZAHL); t("Ohne Schrifterkennung gibt es Tasten", s.locator(".pad").count() == 1)

    s = seite(b); s.evaluate("dcOeffnen()"); foto(s, "denkcheck_start"); s.evaluate("dcLos('A')"); m = s.evaluate(MASS); t("Denk-Check startet", s.evaluate("SESS.kind") == "denkcheck" and not m, m); foto(s, "denkcheck")
    s.evaluate("() => { SESS.tasks[0] = Object.assign({}, SESS.tasks[0], {type:'zahl', q:'Was ist 7 + 7?', a:14}); TS = null; render(); }")
    t("Im Denk-Check kein Karoblatt", s.locator("#tkaro").count() == 0 and s.locator("#tcanvas").count() == 1)
    s.evaluate("SESS.typed = '3'; grade(false)"); x = s.inner_text("#app"); t("Im Denk-Check kein Richtig oder Falsch", "14" not in x and "Weiter" in x, x)

def weg(b):
    print("Lösungsweg im Bild")
    s = seite(b)
    r = s.evaluate("""() => { const aus = {}, ohne = []; [...DATA.units.flatMap(u => u.tasks), ...DENKCHECK.aufgaben.map(x => x.task)].filter(t => t.type === 'bildzahl').forEach(t => {
        const k = t.kern, art = k.art + (k.modus ? '/' + k.modus : '') + (k.frage ? '/' + k.frage : ''); aus[art] = (aus[art] || 0) + 1; if(!tHatWeg(t)) ohne.push(art); });
      return {aus, ohne}; }""")
    t(f"Jede Bildaufgabe zeigt den Weg {r['aus']}", not r["ohne"], r["ohne"])
    r = s.evaluate("""() => { const t = DATA.units.flatMap(u => u.tasks).find(t => t.type === 'bildzahl' && t.kern.art === 'karte'); return tOverlay(Object.assign({}, t, {a:t.a + 1})); }""")
    t("Passt der Weg nicht zur Lösung, wird nichts gezeichnet", r == "", r)
    for art in ("umfang", "karte", "wuerfelgebaeude", "quader"):
        s.evaluate("""art => { const u = DATA.units.find(u => u.tasks.some(t => t.type === 'bildzahl' && (t.kern.art === art || t.kern.frage === art)));
          const t = u.tasks.find(t => t.type === 'bildzahl' && (t.kern.art === art || t.kern.frage === art));
          beginSession({kind:'unit', unitId:u.id, title:u.title, tasks:[Object.assign({}, t, {skill:u.skill})]}); SESS.typed = String(t.a - 1); grade(false); }""", art); foto(s, f"weg_{art}")
    for typ in ("wahl", "positionen", "logikgitter", "roboter", "bildwahl", "legen", "gitter", "ordnen", "zuordnen", "wahrfalsch", "entdecken"):
        s.evaluate("""typ => { const u = DATA.units.find(u => u.tasks.some(t => t.type === typ)), t = u.tasks.find(t => t.type === typ);
          beginSession({kind:'unit', unitId:u.id, title:u.title, intro:u.intro, tasks:[Object.assign({}, t, {skill:u.skill})]}); }""", typ); s.wait_for_timeout(60); foto(s, f"typ_{typ}")

def lernzeit(b):
    """Die Uhr der Seite wird gestellt, damit Minuten nicht wirklich vergehen müssen."""
    print("Lernzeit")
    s = b.new_context(viewport={"width": 1280, "height": 752}).new_page(); s.fehler = []
    s.add_init_script(ERSATZ); s.clock.install(time="2026-12-28T15:00:00"); s.goto(SEITE.as_uri()); s.clock.run_for(500)
    s.evaluate(FERTIG); sek = lambda tag="2026-12-28": s.evaluate("t => S.zeit.tage[t] || 0", tag)
    tipp = lambda: s.evaluate("document.dispatchEvent(new Event('pointerdown'))")
    warte = lambda n: s.clock.run_for(n * 1000)
    hinweis = lambda: s.evaluate("(document.getElementById('lzhinweis') || {}).textContent || ''")
    runde = lambda: (s.evaluate(ZAHL), tipp())
    antwort = lambda ok="true": s.evaluate(f"() => {{ if(SESS.answered) nextTask(); grade({ok}); }}")
    versteckt = lambda v: s.evaluate("v => { Object.defineProperty(document, 'hidden', {value:v, configurable:true}); document.dispatchEvent(new Event('visibilitychange')); }", v)
    zu = lambda: s.evaluate("view.name === 'home' && SESS === null")
    warte(60); tipp(); t("Auf der Startseite zählt nichts", sek() == 0, sek())
    runde(); warte(60); antwort(); t("Eine Minute bis zur Antwort zählt als eine Minute", 59 <= sek() <= 61, sek())
    s.evaluate("SESS = null; go('home')"); a = sek(); runde()
    for _ in range(5): warte(60); tipp()
    t("Herumtippen ohne Antwort bringt nichts", sek() == a, sek() - a)
    antwort(); t("Mit der Antwort zählt die Zeit davor", 299 <= sek() - a <= 301, sek() - a)
    s.evaluate("SESS = null; go('home')"); a = sek(); runde(); warte(1); antwort("false")
    t("Blitzschnell falsch geraten zählt nicht", sek() == a, sek() - a)
    s.evaluate("SESS = null; go('home')"); a = sek(); runde()
    for _ in range(20): warte(60); tipp()
    antwort(); t("Eine einzelne Antwort bringt höchstens zehn Minuten", sek() - a == 600, sek() - a)

    s.evaluate("SESS = null; go('home')"); a = sek(); runde(); warte(3); antwort()
    for _ in range(15): warte(60); tipp()
    s.evaluate("SESS = null; go('home')"); t("Herumtippen nach der letzten Antwort bringt höchstens eine Minute", sek() - a <= 63, sek() - a)

    # Zwei Minuten ohne Eingabe
    s.evaluate("SESS = null; go('home')"); a = sek(); runde(); warte(30); antwort(); tipp(); warte(20); tipp()
    warte(85); t("Vor 90 Sekunden kommt keine Nachfrage", hinweis() == "" and not zu(), hinweis())
    warte(10); t("Danach fragt die App nach", "noch da" in hinweis(), hinweis())
    tipp(); t("Ein Tipp genügt, die Übung bleibt offen", hinweis() == "" and not zu())
    vorher = s.evaluate("() => [S.stats.answers, JSON.stringify(S.units)]"); warte(115); t("Kurz vor zwei Minuten ist sie noch offen", not zu())
    warte(10); t("Nach zwei Minuten schließt sich die Übung", zu() and "Pause!" in hinweis(), hinweis())
    t("Die zwei Minuten zählen nicht, alles davor schon", 88 <= sek() - a <= 91, sek() - a)
    t("Antworten bleiben, kein Vermerk als Abbruch", s.evaluate("() => [S.stats.answers, JSON.stringify(S.units)]") == vorher
      and s.evaluate("() => S.log.ev.filter(e => e.e === 's').pop().z") == 2 and not s.evaluate("() => !!GEF.nachfrage"))
    a = sek(); warte(600); tipp(); t("Danach zählt nichts weiter, der Hinweis geht weg", sek() == a and hinweis() == "", sek() - a)
    a = sek(); runde(); warte(125); t("Ohne eine einzige Antwort zählt eine Runde nicht", zu() and sek() == a, sek() - a)

    # App im Hintergrund, verstellte Uhr
    a = sek(); runde(); warte(20); tipp(); versteckt(True); warte(60); versteckt(False); warte(10); antwort()
    t("Im Hintergrund zählt nichts", 29 <= sek() - a <= 31, sek() - a)
    versteckt(True); warte(300); t("Im Hintergrund wird nichts geschlossen", not zu())
    versteckt(False); t("Nach langer Pause zurück: Übung ist zu", zu())
    a = sek(); runde(); s.evaluate("lz.letzte = lz.bis = Date.now() + 3600000"); warte(10); antwort()
    t("Zurückgestellte Uhr bringt nichts", 0 <= sek() - a <= 11, sek() - a)
    s.evaluate("SESS = null; go('home')")
    s.evaluate("() => { dcOeffnen(); dcLos(view.opts.runde); }")
    if s.evaluate("!!SESS && SESS.kind === 'denkcheck'"):
        warte(125); t("Auch der Denk-Check schließt sich und bleibt fortsetzbar", zu() and s.evaluate("!!dcOffenerLauf()"))
    else: t("Denk-Check ließ sich starten", False, s.evaluate("view.name"))
    r = s.evaluate("() => [899, 900, 14400].map(x => { S.zeit.tage[tagKey(Date.now())] = x; return konto().min; })")
    t("Minuten an den Grenzen, keine Obergrenze", r == [14, 15, 240], r); t("kein Fehler im Skript", not s.fehler, s.fehler)

def tageswechsel(b):
    print("Tageswechsel")
    s = b.new_context(viewport={"width": 1280, "height": 752}).new_page(); s.fehler = []
    s.add_init_script(ERSATZ); s.clock.install(time="2026-12-28T23:58:00"); s.goto(SEITE.as_uri()); s.clock.run_for(500)
    s.evaluate(FERTIG); s.evaluate(ZAHL); s.clock.run_for(60000); s.evaluate("grade(true)"); s.clock.run_for(80000); s.evaluate("() => { nextTask(); if(SESS) grade(true); }")
    r = s.evaluate("S.zeit.tage"); t("Über Mitternacht: gezählt wird am Tag der Antwort", 59 <= r.get("2026-12-28", 0) <= 61 and 78 <= r.get("2026-12-29", 0) <= 81, r)
    t("Neuer Tag: neue Mission", s.evaluate("mission().bits") == 0)

def mission(b):
    print("Mission und Ergebnis")
    s = seite(b, vorher=GESPIELT); s.click(".tmission .los"); t("Mission startet das neue Paket", s.evaluate("SESS && SESS.kind === 'unit' && !SESS.wahl"))
    s.evaluate("() => { while(SESS){ if(!SESS.answered) grade(SESS.i > 1); nextTask(); } }"); s.wait_for_timeout(100)
    m = s.evaluate(MASS); t("Ergebnisseite passt", s.evaluate("view.name") == "result" and not m, m); foto(s, "ergebnis")
    t("Schritt 2 ist abgehakt", s.evaluate("mission().bits") == 3)
    s.evaluate("tLust(1)"); t("„Spiegeln und Drehen“ startet das Richtige", s.evaluate("['geo_spiegel','geo_drehen','geo_symm'].includes(SESS.skill) && SESS.wahl"))
    s.evaluate("() => { while(SESS){ if(!SESS.answered) grade(true); nextTask(); } }"); s.wait_for_timeout(100)
    m = s.evaluate(MASS); t("Mission voll: Fundstück auf der Ergebnisseite", "Fundstück" in s.inner_text(".terg") and s.evaluate("mission().fertig") and not m, m); foto(s, "ergebnis_fund")
    s.evaluate("go('home')"); foto(s, "home_fertig"); m = s.evaluate(MASS); t("Heute nach der Mission passt", not m, m)
    t("kein Fehler im Skript", not s.fehler, s.fehler)

TEILE = [(seiten, *g) for g in GROESSEN] + [(aufgaben, *g, e, dc) for g in GROESSEN for e in ("stift", "tasten") for dc in (False, True)] \
      + [(stift,), (weg,), (lernzeit,), (tageswechsel,), (mission,)]

def teil(i):
    """Ein Teil im eigenen Prozess mit eigenem Browser. Liefert Ausgabe, bestanden, gescheitert."""
    global ok, fehl
    ok = fehl = 0; puffer = io.StringIO()
    with contextlib.redirect_stdout(puffer):
        try:
            with sync_playwright() as p:
                b = p.chromium.launch(); TEILE[i][0](b, *TEILE[i][1:]); b.close()
        except Exception as e: t(f"Teil {TEILE[i][0].__name__} läuft durch", False, e)
    return puffer.getvalue(), ok, fehl

if __name__ == "__main__":
    summe = [0, 0]
    with ProcessPoolExecutor(max(1, min(5, (os.cpu_count() or 2) // 2))) as pool:
        for text, gut, schlecht in pool.map(teil, range(len(TEILE))):
            print(text, end="", flush=True); summe[0] += gut; summe[1] += schlecht
    print(f"\n{summe[0]}/{sum(summe)} bestanden")
    sys.exit(1 if summe[1] else 0)
