# -*- coding: utf-8 -*-
"""Klickt die fertige index.html komplett durch — wie ein Kind, nur schneller.

Jeder Aufgabentyp wird echt bedient: Ziffernfeld tippen, Karten in Reihenfolge
legen, Paare verbinden, Felder antippen. Am Ende muss der Fortschritt ein
Neuladen überstehen. Jeder JS-Fehler lässt den Test durchfallen.

  .venv/bin/python build/smoke_test.py
"""
import contextlib
import io
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import testhilfe as T

APP = Path(__file__).resolve().parent.parent / "index.html"
SHOTS = Path("/tmp/mathcraft_shots")

# Redmi Note 13 Pro: 1080x2400 bei DPR 2.75 ≈ 393x873 CSS-Pixel
PHONE = {"width": 393, "height": 873}

# Playwright wartet vor jedem Klick, bis das Ziel „ruhig“ steht. Die App animiert
# ständig (Einblenden, Fuchs, Puls); jeder Klick kostete dadurch gut eine Viertel-
# sekunde, bei 121 Paketen mit je ~15 Aufgaben über zehn Minuten — der Test lief
# in sein Zeitlimit und sah aus wie ein Hänger (kein Dialog, keine Netzanfrage).
# Ohne Animationen klickt derselbe Test in einem Zehntel der Zeit. Verändert wird
# nur die Darstellung der Seite im Test, nichts an der App.
RUHIG = "*,*::before,*::after{animation:none!important;transition:none!important}"


def solve(page):
    """Löst die gerade angezeigte Aufgabe richtig. Rückgabe: Typ der Aufgabe."""
    typ = page.evaluate("() => SESS ? SESS.tasks[SESS.i].type : null")
    if typ is None:
        return None

    if typ == "entdecken":
        page.click("#cont")
        return typ

    if typ in ("zahl", "mehrschritt"):
        # Alle Schritte nacheinander über das Ziffernfeld eingeben
        while True:
            done = page.evaluate("""() => {
              const t = SESS.tasks[SESS.i];
              const soll = t.type === 'zahl' ? t.a : t.steps[SESS.step].a;
              return {ziffern: String(soll).replace('.', ','), fertig: SESS.answered};
            }""")
            if done["fertig"]:
                break
            for ch in done["ziffern"]:
                if ch.isdigit():
                    page.click(f".pad button:has-text('{ch}')")
            page.click(".pad button.act")
            page.wait_for_timeout(80)
            if page.evaluate("() => SESS.answered"):
                break
        return typ

    if typ in ("wahl",) or (typ == "gitter" and page.evaluate(
            "() => !SESS.tasks[SESS.i].cell")):
        page.evaluate("() => chooseMc(SESS.tasks[SESS.i].correct)")
        return typ

    if typ == "wahrfalsch":
        page.evaluate("() => grade(SESS.tasks[SESS.i].a === true ? true : true)")
        return typ

    if typ == "ordnen":
        page.evaluate("""() => {
          const t = SESS.tasks[SESS.i];
          t.order.forEach(i => pickChip(i));
        }""")
        return typ

    if typ == "zuordnen":
        page.evaluate("""() => {
          const t = SESS.tasks[SESS.i];
          // rightOrder[j] sagt, welche linke Karte auf Platz j rechts gehört
          SESS.rightOrder.forEach((src, j) => { pickLeft(src); pickRight(j); });
        }""")
        return typ

    if typ == "gitter":
        page.evaluate("() => { const c = SESS.tasks[SESS.i].cell; pickCell(c[0], c[1]); }")
        return typ

    if typ == "logikgitter":
        page.evaluate("() => chooseLogik(SESS.tasks[SESS.i].richtig)")
        return typ

    if typ == "roboter":
        # Drei Modi (SPEC §2/§9) — je einer nach der jeweiligen Wertungsregel
        # der App. Die Ablauf-Animation läuft parallel per setTimeout und
        # blockiert grade() nicht: #cont steht sofort nach dem Aufruf da.
        modus = page.evaluate("() => SESS.tasks[SESS.i].modus")
        if modus == "ziel":
            page.evaluate("""() => {
              const t = SESS.tasks[SESS.i];
              const erg = simuliereRoboter(t, t.programm);
              pickRoboterZelle(erg.ende[0], erg.ende[1]);
            }""")
        elif modus == "programm":
            page.evaluate("""() => {
              const t = SESS.tasks[SESS.i];
              SESS.prog = t.loesung.beispiel.slice();
              startRoboterProgramm();
            }""")
        else:  # reparieren
            page.evaluate("() => { const t = SESS.tasks[SESS.i]; tapBefehl(t.loesung.index); }")
        return typ

    if typ == "bildwahl":
        # Merkbild: die Optionen erscheinen erst nach merken_ms — wie ein Kind
        # abwarten, statt in die noch ausgeblendete Auswahl zu greifen.
        if page.evaluate("() => !!SESS.tasks[SESS.i].merken_ms"):
            page.wait_for_selector(".bw-opt", timeout=15000)
        page.locator(".bw-opt").nth(page.evaluate("() => SESS.tasks[SESS.i].richtig")).click()
        return typ

    if typ == "legen":
        # Wie ein Kind: Figuren antippen, „✓ Legen“, am Ende „Das sind alle!“
        # bzw. die Zahl über das Ziffernfeld.
        info = page.evaluate("""() => { const t = SESS.tasks[SESS.i];
          return {modus: t.modus, a: t.a, alle: legenAlle(t)}; }""")
        if info["modus"] == "zaehlen":
            # erst ein freiwilliger Versuch auf dem Brett, dann die Zahl
            if info["alle"]:
                for i in info["alle"][0]:
                    page.locator(".lg-fig").nth(i).click()
                page.click("button:has-text('Legen')")
            for ch in str(info["a"]):
                page.click(f".pad button:has-text('{ch}')")
            page.click(".pad button.act")
        else:
            for anordnung in info["alle"]:
                for i in anordnung:
                    page.locator(".lg-fig").nth(i).click()
                page.click("button.primary:has-text('Legen')")
            page.click("button:has-text('Das sind alle')")
        return typ

    if typ == "bildzahl":
        soll = str(page.evaluate("() => SESS.tasks[SESS.i].a")).replace(".", ",")
        for ch in soll:
            if ch.isdigit():
                page.click(f".pad button:has-text('{ch}')")
        page.click(".pad button.act")
        return typ

    if typ == "positionen":
        page.evaluate("() => choosePosition(SESS.tasks[SESS.i].richtig)")
        return typ

    raise AssertionError(f"unbekannter Aufgabentyp im Test: {typ}")


def play(page, label=""):
    """Spielt die laufende Session zu Ende. Rückgabe: Menge der Aufgabentypen."""
    seen, steps = set(), 0
    while page.evaluate("() => !!SESS") and steps < 400:
        steps += 1
        t = solve(page)
        if t is None:
            break
        seen.add(t)
        page.wait_for_timeout(60)
        if page.locator("#cont").count() and page.evaluate("() => SESS && SESS.answered"):
            page.click("#cont")
            page.wait_for_timeout(60)
    return seen, steps


def teil(nr, von):
    """Jedes `von`-te Paket ab `nr`, im eigenen Browser mit eigenem Speicher.
    Teil 0 prüft zusätzlich Neuladen, Wiederholen, Denk-Check und Nebenansichten."""
    puffer = io.StringIO()
    with contextlib.redirect_stdout(puffer):
        try:
            gespielt, typen, fehler = lauf(nr, von)
        except Exception as e:                      # ein Absturz ist ein Fehler, kein leerer Teil
            gespielt, typen, fehler = 0, set(), [f"Teil {nr}: {type(e).__name__}: {str(e)[:600]}"]
    return puffer.getvalue(), gespielt, typen, fehler


def main():
    von = max(1, min(6, (os.cpu_count() or 2) // 2))
    with ProcessPoolExecutor(von) as pool:
        teile = list(pool.map(teil, range(von), [von] * von))
    print("".join(t[0] for t in teile), end="")
    gespielt, typen = sum(t[1] for t in teile), set().union(*(t[2] for t in teile))
    fehler = [f for t in teile for f in t[3]]
    print(f"  {gespielt} Pakete durchgespielt ({von} Teile nebeneinander)")
    print(f"  Aufgabentypen bedient: {', '.join(sorted(typen))}")
    import json
    soll = len(json.loads((APP.parent / "data" / "units_seed.json").read_text("utf-8"))["units"])
    if gespielt != soll:
        fehler.append(f"nur {gespielt} von {soll} Paketen gespielt")
    if fehler:
        print("\nProbleme:", *fehler, sep="\n  ")
        return 1
    print(f"\n✅ Alles durchgelaufen, keine JS-Fehler  (Bilder in {SHOTS})")
    return 0


def lauf(nr, von):
    from playwright.sync_api import sync_playwright
    SHOTS.mkdir(exist_ok=True)
    fehler = []

    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_context(viewport=PHONE).new_page()
        page.on("pageerror", lambda e: fehler.append(f"JS: {e}"))
        T.ohne_dienst(page)
        page.goto(APP.as_uri())
        page.add_style_tag(content=RUHIG)
        page.wait_for_timeout(500)

        # Elternwunsch 02.09.2026: davor fragt die App einmal nach dem
        # Spielernamen des Kindes — "Später" tippen, das blockiert wie der
        # Taufe-Dialog jeden weiteren Klick auf der Startseite.
        page.wait_for_selector(".gef-modal", timeout=3000)
        if page.locator("#spielerNameFeld").count():
            page.click("button:has-text('Später')")
            page.wait_for_timeout(200)

        # D5: beim allerersten Start fragt der Würfelfuchs nach einem Namen —
        # ein Vorschlag antippen, sonst blockiert der Dialog jeden weiteren
        # Klick auf der Startseite (er sitzt bewusst über allem anderen).
        page.wait_for_selector(".gef-vorschlag", timeout=3000)
        page.locator(".gef-vorschlag").first.click()
        page.wait_for_timeout(200)

        n_units = page.evaluate("() => DATA.units.length")
        print(f"  {n_units} Pakete geladen")
        page.screenshot(path=str(SHOTS / "01_start.png"))

        page.click("text=Karte")
        page.wait_for_timeout(300)
        welten = page.evaluate("() => document.querySelectorAll('.uc').length")
        print(f"  Karte: {welten} Welten")
        page.screenshot(path=str(SHOTS / "02_karte.png"))

        # Jedes Paket im Grundstock einmal komplett durchspielen
        alle_typen, gespielt = set(), 0
        for i in range(nr, n_units, von):
            page.evaluate(f"() => {{ const u = DATA.units[{i}]; startUnit(u.id); }}")
            page.wait_for_timeout(150)
            typen, steps = play(page)
            alle_typen |= typen
            gespielt += 1
            if steps >= 400:
                fehler.append(f"Paket {i} kam nicht zum Ende (Endlosschleife?)")
            if i == 0:
                page.screenshot(path=str(SHOTS / "03_ergebnis.png"))

        if nr:
            b.close()
            return gespielt, alle_typen, fehler

        # Fortschritt muss ein Neuladen überstehen
        xp = page.evaluate("() => S.profile.xp")
        sterne = page.evaluate("() => Object.keys(S.units).length")
        page.reload()
        page.add_style_tag(content=RUHIG)
        page.wait_for_timeout(400)
        xp2 = page.evaluate("() => S.profile.xp")
        if xp2 != xp or xp == 0:
            fehler.append(f"XP nach Neuladen: {xp2} statt {xp}")
        print(f"  XP nach Neuladen: {xp2} · {sterne} Pakete mit Sternen")

        # Wiederholen muss anspringen, sobald etwas fällig ist
        page.evaluate("""() => {
          Object.values(S.skills).forEach(x => { if(x.l > 0) x.d = 0; });
          save(); go('home');
        }""")
        page.wait_for_timeout(300)
        if page.evaluate("() => dueSkills().length") > 0:
            page.click("text=Wiederholen")
            page.wait_for_timeout(300)
            if not page.evaluate("() => !!SESS"):
                fehler.append("Wiederholen startet keine Session")
            else:
                typen, _ = play(page)
                print(f"  Wiederholen: {len(typen)} Aufgabenarten")
        page.screenshot(path=str(SHOTS / "04_ende.png"))

        # Denk-Check (V3/G4): beide Runden wie ein Kind, über die Karte auf der
        # Startseite. Das Merkbild wird hier auf 0,3 s gekürzt, damit der Test
        # nicht viermal sechs Sekunden wartet; den echten Ablauf prüft logic_test.
        stand = page.evaluate("""() => { S.settings.modus = 'v2'; save(); go('home');
          DENKCHECK.aufgaben.forEach(a => { if(a.task.merken_ms) a.task.merken_ms = 300; });
          return {xp: S.profile.xp, heute: S.profile.todayCount, ev: S.log.ev.length}; }""")
        page.wait_for_timeout(200)
        page.click("button.dc-karte")
        page.click("button:has-text('Los geht')")
        typen_a, schritte_a = play(page)
        if page.evaluate("() => view.name + ':' + view.opts.phase") != "denkcheck:rundeFertig":
            fehler.append("Denk-Check: nach Runde A fehlt der Zwischenstand")
        page.screenshot(path=str(SHOTS / "06_denkcheck_a.png"))
        page.click("text=Weiter mit Runde B")
        page.click("button:has-text('Los geht')")
        typen_b, schritte_b = play(page)
        if page.evaluate("() => view.name + ':' + view.opts.phase") != "denkcheck:ergebnis":
            fehler.append("Denk-Check: nach Runde B fehlt das Ergebnis")
        page.screenshot(path=str(SHOTS / "07_denkcheck_ergebnis.png"))
        dc = page.evaluate("""() => ({fertig: !!S.denkcheck.laeufe.slice(-1)[0].fertig,
          a: S.log.ev.filter(e => e.e === 'a' && e.u === 'denkcheck').length,
          c: S.log.ev.filter(e => e.e === 'c').length, xp: S.profile.xp,
          heute: S.profile.todayCount, ohneCheck: S.log.ev.length})""")
        if not (dc["fertig"] and dc["a"] == 36 and dc["c"] == 9):
            fehler.append(f"Denk-Check: unvollständig {dc}")
        if dc["xp"] != stand["xp"] or dc["heute"] != stand["heute"]:
            fehler.append(f"Denk-Check hat XP/Tagesziel verändert: {stand} -> {dc}")
        print(f"  Denk-Check: Runde A {schritte_a} und B {schritte_b} Schritte; "
              f"Typen {', '.join(sorted(typen_a | typen_b))}")

        # Nebenansichten dürfen nicht krachen
        for name in ("badges", "stats", "settings"):
            page.evaluate(f"() => go('{name}')")
            page.wait_for_timeout(150)
        page.screenshot(path=str(SHOTS / "05_stats.png"))

        b.close()
    return gespielt, alle_typen, fehler


if __name__ == "__main__":
    sys.exit(main())
