# -*- coding: utf-8 -*-
"""Entwürfe der Tablet-App (Querformat, 1280 x 760 nutzbar). Baut entwurf.html und je Bild ein PNG.
   Aufruf: .venv/bin/python entwurf/tablet/bauen.py
   Die Pakete sind echt (data/units_seed.json), Sterne, Minuten und Fundstücke sind Beispiele."""
import json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

HIER = Path(__file__).resolve().parent
WURZEL = HIER.parent.parent
sys.path.insert(0, str(WURZEL / "build"))
from disziplinen import DISZIPLINEN
R, F = "../../img/raw/", "../../img/avatar_fuchs/"

GLYPH = {  # Ziffern wie mit dem Stift, Grundlinie y=100, Höhe 60
 "1": (34, "M6 56 C14 52 20 46 24 40 C23 60 23 82 24 100"),
 "3": (44, "M6 48 C14 36 36 38 33 54 C31 66 20 68 15 68 C28 67 40 74 36 88 C32 104 10 104 4 92"),
 "4": (46, "M24 40 C18 56 10 68 4 80 C16 79 30 79 42 78 M31 62 C30 76 30 90 31 102"),
 "5": (44, "M36 41 L12 42 C11 52 10 58 9 66 C22 58 40 66 37 82 C34 102 12 104 4 93"),
 "+": (44, "M6 72 L36 71 M21 56 L22 87"),
 "=": (44, "M6 64 L36 63 M6 79 L36 78"),
}
def hand(text, farbe="#f2eeff", breite=5):
    x, out = 0, ""
    for i, b in enumerate(text):
        w, d = GLYPH[b]
        out += f'<path transform="translate({x},{(-2, 1, 0, 2, -1)[i % 5]})" d="{d}"/>'
        x += w + 6
    return (f'<svg viewBox="-4 30 {x + 4} 80" fill="none" stroke="{farbe}" stroke-width="{breite}" '
            f'stroke-linecap="round" stroke-linejoin="round">{out}</svg>')

ZELLEN = [(0, 1), (0, 2), (1, 1), (2, 0), (2, 1), (2, 2)]     # echte Aufgabe aus geo_flaeche_umfang, Umfang 14
def figur(zaehlen=False):
    out = "".join(f'<path class="gi" d="M{i*50} 0V250M0 {i*50}H250"/>' for i in range(6))
    out += "".join(f'<rect x="{c*50+50}" y="{r*50+50}" width="50" height="50"/>' for r, c in ZELLEN)
    if zaehlen:
        kanten = [((r, c), d) for r, c in ZELLEN for d in ((-1, 0), (0, 1), (1, 0), (0, -1)) if (r+d[0], c+d[1]) not in ZELLEN]
        assert len(kanten) == 14
        # am Rand entlang ordnen: Kante als Punktpaar, im Uhrzeigersinn verkettet
        eck = {(-1, 0): ((0, 0), (0, 1)), (0, 1): ((0, 1), (1, 1)), (1, 0): ((1, 1), (1, 0)), (0, -1): ((1, 0), (0, 0))}
        seg = {}
        for (r, c), d in kanten:
            a, b = eck[d]; seg[(r+a[0], c+a[1])] = ((r+b[0], c+b[1]), d)
        p, n = (0, 1), 0
        while seg:
            q, d = seg.pop(p); n += 1
            x, y = (p[1]+q[1])*25 + 50 + d[1]*12, (p[0]+q[0])*25 + 50 + d[0]*11
            out += f'<path class="ra" d="M{p[1]*50+50} {p[0]*50+50}L{q[1]*50+50} {q[0]*50+50}"/><text x="{x}" y="{y+4}">{n}</text>'
            p = q
    return f'<svg class="figur" viewBox="-2 -2 254 254">{out}</svg>'

IC = {
 "heute": "M4 11 12 4l8 7v9h-5v-6H9v6H4z", "karte": "M4 6l5-2 6 2 5-2v14l-5 2-6-2-5 2zM9 4v14M15 6v14",
 "ueben": "M4 20l4-1L20 7l-3-3L5 16zM14 7l3 3", "schatz": "M12 3l2.6 5.6 6 .7-4.5 4.1 1.2 6L12 16.5 6.7 19.4l1.2-6L3.4 9.3l6-.7z",
 "mehr": "M5 7h14M5 12h14M5 17h14",
}
def leiste(aktiv):
    punkte = [("heute", "Heute"), ("karte", "Karte"), ("ueben", "Üben"), ("schatz", "Sammlung"), ("mehr", "Mehr")]
    return "<nav>" + "".join(f'<a class="{"an" if k == aktiv else ""}"><svg viewBox="0 0 24 24"><path d="{IC[k]}"/></svg><span>{t}</span></a>' for k, t in punkte) + "</nav>"

HEUTE = f"""<section class="s" id="heute">{leiste("heute")}<main class="heute">
 <div class="mission"><img src="{R}mot2.png"><div class="schleier"></div><div class="in">
   <div><div class="ober">Mission heute · etwa 15 Minuten</div><h1>Bereit zum Abflug?</h1></div>
   <ol><li class="fertig"><i>✓</i><b>Aufwärmen</b><span>6 Aufgaben gelöst</span></li>
       <li class="jetzt"><i>2</i><b>Neues Rätsel</b><span>Wer steht wo?</span></li>
       <li><i>3</i><b>Du wählst</b><span>🤖 oder 🪞</span></li></ol>
   <button class="los">▶ Weiter mit dem Rätsel</button></div></div>
 <div class="konto karte"><div class="ober">Dein Zeitkonto</div>
   <div class="uhr"><svg viewBox="0 0 120 120"><circle cx="60" cy="60" r="50"/><circle class="v" cx="60" cy="60" r="50" pathLength="100" stroke-dasharray="80 100"/></svg><div><b>12</b><span>Minuten gelernt</span></div></div>
   <p><b>Noch 3 Minuten</b>, dann hast du 30 Minuten Freizeit verdient.</p><small>Heute noch möglich: 60 Minuten extra</small></div>
 <div class="fuchs karte"><img src="{F}winkt.webp"><p>Das Rätsel gestern war knifflig. Heute knacken wir es!</p></div>
 <div class="stand karte"><div class="ober">Deine Superkräfte</div><div class="kraft"><span>🌀<b>Muster</b></span><span>🪞<b>Spiegeln</b></span><span>🤖<b>Roboter</b></span></div>
   <div class="leg"><span><b>7</b> gemeistert</span><span class="w"><b>39</b> Sterne</span></div></div>
 <div class="saison karte"><div class="ober">Saison Januar · Im Weltraum</div><div class="stuecke"><i>🚀</i><i>🪐</i><i>👽</i><i class="zu">?</i><i class="zu">?</i><i class="zu">?</i></div>
   <div class="leg"><span><b>3</b> von 12 Fundstücken</span></div></div>
</main></section>"""

UNITS = json.loads((WURZEL / "data/units_seed.json").read_text("utf-8"))["units"]
UNITS = list(UNITS.values()) if isinstance(UNITS, dict) else UNITS
def pakete(key): return sorted((u for u in UNITS if u["skill"] in DISZIPLINEN[key]["skills"]), key=lambda u: (u["stage"], u["skill"]))
BILD = {"muster": "muster", "logik": "logik", "algorithmik": "algo", "kombinatorik": "komb", "raum": "geo"}
NAME = {"muster": "Muster", "logik": "Logik", "algorithmik": "Roboter", "kombinatorik": "Strategie", "raum": "Raum & Form"}
FERTIG = {"muster": 9, "logik": 3, "algorithmik": 6, "kombinatorik": 2, "raum": 8}
RAUM = pakete("raum")
def kachel(i, u):
    s = 3 if i < 6 else 2 if i < 8 else -1 if i == 8 else 0
    return (f'<a class="{"ok" if s > 0 else "jetzt" if s < 0 else ""}"><b>{i+1}</b><span>{u["title"].split(" · ")[0]}</span>'
            f'<em>{"★" * s if s > 0 else "hier weiter" if s < 0 else ""}</em></a>')
KARTE = f"""<section class="s" id="karte">{leiste("karte")}<main class="lk"><div class="kap">""" + "".join(
  f'<a class="{"an" if k == "raum" else ""}"><img src="{R}{BILD[k]}.png"><div><b>{NAME[k]}</b><div class="mini"><i style="width:{FERTIG[k]/len(pakete(k))*100:.0f}%"></i></div><span>{FERTIG[k]} von {len(pakete(k))}</span></div></a>'
  for k in DISZIPLINEN) + f"""<a><img src="{R}plus.png"><div><b>Rechnen</b><div class="mini"><i style="width:30%"></i></div><span>Schulstoff</span></div></a></div>
 <div class="weg"><header><img src="{R}geo.png"><div class="schleier"></div><div><div class="ober">Formen im Kopf drehen, spiegeln, falten</div><h2>Raum &amp; Form</h2></div>
   <button class="los klein">▶ Weiter mit 9</button></header><div class="pk">{"".join(kachel(i, u) for i, u in enumerate(RAUM))}</div></div></main></section>"""

def aufgabe(id_, bild, feld):
    return f"""<section class="s ueb" id="{id_}"><div class="kopf"><button>✕</button><div class="fort"><i style="width:50%"></i></div><span>Fläche und Umfang · 3 von 6</span></div>
 <main class="stift"><div class="frage rech"><div class="bildfeld">{bild}</div><div class="unten"><h2>Wie lang ist der Rand?</h2><p>Zähl die Kästchenseiten.</p><button class="ton">🔊 Vorlesen</button></div></div>
 <div class="feld">{feld}</div></main></section>"""

STIFT = aufgabe("stift", figur(), f"""<div class="zwei"><div class="blatt kariert"><em>Zum Ausprobieren</em>{hand("5+4+5", "#b3a9d2", 4)}</div>
  <div class="blatt antwort"><em>Deine Antwort</em>{hand("14")}</div></div>
 <div class="lies"><span>Ich lese</span><b>14</b><small>Stimmt das nicht? Wisch weg und schreib neu.</small></div>
 <div class="tasten"><button>Zurück</button><button>Wegwischen</button><button>Tasten</button><button class="los">Prüfen</button></div>""")
FALSCH = aufgabe("rueckmeldung", figur(True), f"""<div class="blatt antwort"><em>Deine Antwort</em>{hand("13", "#ffb238")}</div>
 <div class="rueck"><img src="{F}gruebelt.webp"><div><h3>Fast! Eine Seite fehlt dir.</h3><p>Schau links: Ich habe jede Seite gezählt. Es sind <b>14</b>. Fahr mit dem Stift einmal am Rand entlang.</p></div></div>
 <div class="tasten"><button>🔊 Vorlesen</button><button class="los">Weiter</button></div>""")

CSS = """
:root{--bg:#0e0a1f;--k:#1b1630;--k2:#262040;--li:#3a3358;--t:#f2eeff;--d:#b3a9d2;--co:#ff6a4d;--pi:#ff4d94;--am:#ffb238;--te:#25d0c0}
*{box-sizing:border-box;margin:0}body{background:#05030c;color:var(--t);font:17px/1.4 Roboto,"Noto Sans",system-ui,sans-serif;padding:24px;display:grid;gap:28px;justify-content:center}
button{font:inherit;color:inherit;border:0}.s{width:1280px;height:760px;background:var(--bg);display:grid;grid-template-columns:104px 1fr;overflow:hidden;position:relative}
nav{display:flex;flex-direction:column;gap:6px;padding:20px 10px;background:#140f28}nav a{display:grid;justify-items:center;gap:4px;padding:12px 0;border-radius:16px;color:var(--d);font-size:13.500px}
nav svg{width:28px;height:28px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linejoin:round;stroke-linecap:round}nav .an{background:var(--k2);color:var(--t)}nav .an svg{stroke:var(--am)}nav a:last-child{margin-top:auto}
.ober{font-size:15px;color:var(--d);font-weight:600}.karte{background:var(--k);border-radius:22px;padding:20px 22px}
.los{background:linear-gradient(100deg,var(--co),var(--pi));font-weight:750;font-size:19px;padding:17px 28px;border-radius:16px;color:#fff}.klein{font-size:16px;padding:13px 20px}
.schleier{position:absolute;inset:0}h1{font-size:40px;line-height:1.12;letter-spacing:-.6px}h2{font-size:30px}
.heute{display:grid;grid-template-columns:1fr 1fr 340px;grid-template-rows:1fr 156px;gap:18px;padding:20px 22px 20px 18px}
.mission{grid-column:1/3;position:relative;border-radius:26px;overflow:hidden}.mission>img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.mission .schleier{background:linear-gradient(180deg,rgba(14,10,31,.72) 0,rgba(14,10,31,.25) 38%,rgba(14,10,31,.94) 78%)}.mission .in{position:relative;height:100%;display:flex;flex-direction:column;padding:28px 30px}.mission h1{max-width:560px;margin-top:6px}.mission .ober{color:#e6dfff}
ol{list-style:none;padding:0;margin-top:auto;display:grid;grid-template-columns:repeat(3,1fr);gap:12px}li{background:rgba(27,22,48,.9);border-radius:18px;padding:14px 16px 14px 62px;position:relative;display:grid}li b{font-size:18px}li span{color:var(--d);font-size:15px}
li i{position:absolute;left:14px;top:17px;width:36px;height:36px;border-radius:50%;display:grid;place-items:center;font-style:normal;font-weight:800;background:var(--li)}li.fertig i{background:var(--te);color:#06231f}li.jetzt{background:#fff;color:#1b1630}li.jetzt span{color:#5a5078}li.jetzt i{background:var(--co);color:#fff}
.mission .los{margin-top:16px;align-self:flex-start}
.konto{grid-column:3;display:flex;flex-direction:column;align-items:center;text-align:center;justify-content:space-between}.konto .ober{align-self:flex-start}.uhr{position:relative;width:236px}.uhr svg{transform:rotate(-90deg);display:block}.uhr circle{fill:none;stroke:var(--li);stroke-width:9}.uhr .v{stroke:var(--te);stroke-linecap:round}.uhr div{position:absolute;inset:0;display:grid;place-content:center}.uhr b{font-size:62px;line-height:1}.uhr span{color:var(--d);font-size:15px}.konto p{font-size:19px}.konto small{color:var(--d);font-size:15px}
.fuchs{display:flex;align-items:center;gap:14px;padding:12px 18px}.fuchs img{height:124px}.fuchs p{font-size:18px}
.stand,.saison{display:flex;flex-direction:column;justify-content:space-between}.balken{display:flex;gap:4px;height:22px}.balken i{background:var(--te);border-radius:7px}.balken .w{background:var(--am)}
.leg{display:flex;justify-content:space-between;gap:8px;white-space:nowrap;font-size:15px;color:var(--d)}.leg b{color:var(--te);font-size:21px}.leg .w b{color:var(--am)}.stuecke{display:flex;gap:7px}.stuecke i{font-style:normal;font-size:23px;width:43px;height:43px;border-radius:12px;background:var(--k2);display:grid;place-items:center}.stuecke .zu{color:var(--d);background:none;border:2px dashed var(--li);font-size:17px}.saison .leg b{color:var(--am)}
.lk{display:grid;grid-template-columns:372px 1fr;grid-template-rows:minmax(0,1fr);gap:20px;padding:20px 22px 20px 18px;min-height:0}.kap{display:grid;grid-auto-rows:minmax(0,1fr);gap:4px;min-height:0}.kap b{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.kap a>div{min-width:0}.kap a{display:grid;grid-template-columns:84px 1fr;gap:14px;align-items:center;border-radius:16px;padding:4px 14px 4px 8px}.kap img{width:84px;height:60px;object-fit:cover;border-radius:11px}.kap b{font-size:16.500px}.kap span{font-size:14px;color:var(--d)}.kap .an{background:var(--k2)}
.mini{height:6px;border-radius:4px;background:var(--li);margin:5px 0 3px}.mini i{display:block;height:100%;border-radius:4px;background:var(--te)}
.weg{background:var(--k);border-radius:24px;overflow:hidden;display:grid;grid-template-rows:168px 1fr}.weg header{position:relative;display:flex;align-items:flex-end;justify-content:space-between;padding:20px 24px}.weg header>img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:50% 40%}.weg .schleier{background:linear-gradient(90deg,rgba(14,10,31,.9),rgba(14,10,31,.35))}.weg header>div:not(.schleier),.weg header button{position:relative}
.pk{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));grid-auto-rows:1fr;gap:11px;padding:18px 20px}.pk a{border-radius:16px;background:var(--k2);padding:10px 12px;display:flex;flex-direction:column}.pk b{font-size:23px;line-height:1.1}.pk span{font-size:14.500px;color:var(--d)}.pk em{font-style:normal;font-size:15px;margin-top:auto;letter-spacing:1px;color:var(--am)}
.pk .ok{background:#173a45}.pk .ok span{color:#b9dcdc}.pk .jetzt{background:linear-gradient(120deg,var(--co),var(--pi))}.pk .jetzt span,.pk .jetzt em{color:#fff;letter-spacing:0}.pk .test{background:none;border:2px dashed var(--li)}.pk .test em{color:var(--d);letter-spacing:0;font-size:13.500px}
.ueb{grid-template-columns:1fr;grid-template-rows:76px 1fr}.kopf{display:flex;align-items:center;gap:20px;padding:0 24px;color:var(--d)}.kopf button{width:48px;height:48px;border-radius:14px;background:var(--k2);color:var(--t)}.fort{flex:1;height:10px;border-radius:6px;background:var(--li)}.fort i{display:block;height:100%;border-radius:6px;background:linear-gradient(90deg,var(--te),var(--am))}
.stift{display:grid;grid-template-columns:400px 1fr;gap:20px;padding:0 24px 24px;min-height:0}.frage{position:relative;border-radius:24px;overflow:hidden}.frage>img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}.frage .schleier{background:linear-gradient(180deg,rgba(14,10,31,.15) 30%,rgba(14,10,31,.95) 74%)}.frage .in{position:absolute;left:26px;right:26px;bottom:26px}.frage h1{font-size:62px;margin:4px 0 8px}.frage p{color:#ddd5f5;font-size:18px}.frage .ober{color:#ddd5f5}
.feld{display:grid;grid-template-rows:1fr auto auto;gap:14px;min-height:0}.blatt{background:var(--k);border-radius:24px;position:relative;display:grid;place-items:center;min-height:0}
.tinte{width:78%;height:auto;max-height:86%;overflow:visible}.linie{stroke:var(--li);stroke-width:1}.grund{stroke:#6b5fa0;stroke-width:1.6}
.lies{display:grid;grid-template-columns:auto auto 1fr;align-items:baseline;gap:12px;padding:0 6px}.lies span{color:var(--d)}.lies b{font-size:28px;color:var(--te)}.lies small{font-size:15px;color:var(--d);text-align:right}
.tasten{display:flex;gap:12px}.tasten button{background:var(--k2);border-radius:16px;padding:17px 22px;font-weight:650;flex:1}.tasten .los{background:linear-gradient(100deg,var(--co),var(--pi));flex:1.6}
.rueck{background:var(--k);border-radius:24px;padding:16px 24px 16px 14px;display:flex;gap:16px;align-items:center}.rueck img{height:168px}.rueck h3{font-size:24px}.rueck p{color:#ddd5f5;font-size:17px}.buch{display:flex;gap:6px;margin:10px 0}.buch i{font-style:normal;font-size:27px;font-weight:700;width:44px;height:50px;display:grid;place-items:center;border-radius:10px;background:var(--k2)}.buch .fehlt{background:var(--am);color:#2a1a00}
.fuchs img{height:128px}.fuchs p{font-size:19px}.kraft{display:flex;gap:10px}.kraft span{flex:1;background:var(--k2);border-radius:14px;padding:8px 4px;display:flex;align-items:center;justify-content:center;gap:7px;font-size:21px}.kraft b{font-size:15px;font-weight:650}
.kap b{font-size:21px}.kap span{font-size:15px}.kap img{width:112px;height:88px}.kap a{grid-template-columns:112px 1fr}.pk span{line-height:1.2;font-size:14px;overflow-wrap:break-word;hyphens:auto}.weg{min-width:0}
.rech{background:var(--k);display:flex;flex-direction:column;padding:22px}.bildfeld{flex:1;min-height:0;display:grid;place-items:center;background:var(--bg);border-radius:18px;padding:14px}.figur{width:100%;max-height:100%}.figur .gi{stroke:var(--li);stroke-width:1}.figur rect{fill:#1f6f78;stroke:var(--te);stroke-width:1.5}
.figur .ra{stroke:var(--am);stroke-width:5;stroke-linecap:round}.figur text{fill:var(--am);font-size:12px;font-weight:800;text-anchor:middle}.unten{padding:20px 4px 0}.frage.rech h2{font-size:28px;line-height:1.15}.frage.rech p{margin-top:6px}.ton{margin-top:16px;background:var(--k2);border-radius:14px;padding:13px 18px;font-weight:650}
.zwei{display:grid;grid-template-columns:1fr 290px;gap:14px;min-height:0}.blatt em{position:absolute;left:20px;top:16px;font-style:normal;color:var(--d);font-size:15px;font-weight:600}.kariert{background:linear-gradient(var(--li) 1px,transparent 1px) 0 0/34px 34px,linear-gradient(90deg,var(--li) 1px,transparent 1px) 0 0/34px 34px,var(--k)}
.kariert em{background:var(--k);padding:2px 8px;border-radius:8px;left:14px}.kariert svg{width:62%}.antwort{border:2px solid var(--am)}.antwort svg{width:62%;max-height:62%}
"""
(HIER / "entwurf.html").write_text(f'<!doctype html><html lang="de"><meta charset="utf-8"><title>MathCraft Tablet – Entwürfe</title><style>{CSS}</style><body>{HEUTE}{KARTE}{STIFT}{FALSCH}</body></html>', "utf-8")

with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1330, "height": 900})
    pg.goto((HIER / "entwurf.html").as_uri()); pg.wait_for_timeout(500)
    print("Überlauf:", pg.evaluate("""()=>[...document.querySelectorAll('.s *')].filter(e=>!e.closest('svg')&&e.clientHeight&&(e.scrollHeight>e.clientHeight+3||e.scrollWidth>e.clientWidth+3)&&getComputedStyle(e).display!=='inline').map(e=>(e.closest('.s').id+' '+e.tagName+'.'+e.className+' '+e.scrollHeight+'>'+e.clientHeight+' '+e.scrollWidth+'>'+e.clientWidth)).slice(0,20)"""))
    print("Bilder fehlen:", pg.evaluate("[...document.images].filter(i=>!i.naturalWidth).map(i=>i.src)"))
    for i, n in enumerate(["heute", "karte", "stift", "rueckmeldung"], 1):
        pg.locator("#" + n).screenshot(path=str(HIER / f"{i}_{n}.png"))
    b.close()
