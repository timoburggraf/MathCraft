# -*- coding: utf-8 -*-
"""Authentifizierte private MathCraft-Funktionen und öffentliche App-Ressourcen.

Produktionsbetrieb: mathcraft-secure.service unter dedizierter UID mit HTTPS,
minimaler Vault-Projektion und privatem Zustand außerhalb des Projektordners.
Der separate mathcraft-updates.service bietet auf dem alten HTTP-Port lediglich
öffentliche APK/Version/Status. Eltern und Geräte benötigen Authentifizierung.

Die direkte Python-CLI startet nur einen lokalen Entwicklungs-HTTP-Dienst.
Private Routen sind dort absichtlich durch die HTTPS-Prüfung gesperrt.
"""
import argparse
import json
import re
import socket
import sys
import time
from urllib.parse import urlencode
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "build"))     # der Lehrplan liegt beim Bau
import speicher as SP

DIST = ROOT / "dist"
APK = DIST / "MathCraft.apk"
VERSION = DIST / "version.json"
APK_TABLET = DIST / "MathCraft-Tablet.apk"
VERSION_TABLET = DIST / "version-tablet.json"
# Emulatoren dürfen Updates holen, aber nichts melden: Ein Testlauf soll seinen
# erfundenen Stand nie in den echten mischen.
_EMULATOR_RE = re.compile(r"sdk_g?phone|SDK built for|Emulator|emu64")

# A: vorproduzierte Vorlese-Stimmen, siehe build/tts_erzeugen.py. Die Kennung
# ist ein 8-stelliger Hex-crc32 über den vorgelesenen Text (dort audio_id(),
# in src/app.html die identische JS-Entsprechung) — inhaltsadressiert, ein
# Clip ändert sich also nie und darf ewig gecacht werden.
AUDIO_DIR = ROOT / "data" / "audio"
_STIMME_RE = re.compile(r"^[a-z]+$")
_CLIP_RE = re.compile(r"^([0-9a-f]{8})\.opus$")

MAX_BODY = 4 * 1024 * 1024      # eine Ladung von 90 Tagen bleibt weit darunter


def lan_ip():
    """Die Adresse, unter der das Handy den Rechner im WLAN erreicht."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.168.1.1", 1))       # es fließt nichts, nur Routen-Abfrage
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def geraet_von(request):
    """tablet oder handy. Fassungen bis 1.27 nennen ihr Gerät nicht; dort hilft
    die Browser-Kennung: Android-Tablets lassen das Wort „Mobile“ weg."""
    if request.args.get("geraet"):
        return request.args["geraet"]
    ua = request.headers.get("User-Agent", "")
    return "tablet" if "Android" in ua and "AppleWebKit" in ua and "Mobile" not in ua else "handy"


def kanal(geraet):
    """(Begleitzettel, APK, Dateiname) je Gerät. Alles außer "tablet" ist das
    Handy — so fragen auch alte Fassungen."""
    if geraet == "tablet":
        return VERSION_TABLET, APK_TABLET, "MathCraft-Tablet.apk"
    return VERSION, APK, "MathCraft.apk"


def version_info(geraet=None):
    """Was gerade zum Herunterladen bereitsteht."""
    zettel, datei, _ = kanal(geraet)
    if not zettel.exists() or not datei.exists():
        return None
    info = json.loads(zettel.read_text("utf-8"))
    info["size"] = datei.stat().st_size
    info["apk"] = "/app.apk" + ("?geraet=tablet" if geraet == "tablet" else "")
    return info


# Kleines Seitengerüst für Anmeldung und Code-Seite: lesbar auf dem Handy,
# ohne Skript (die CSP der Elternseiten verbietet Skripte ohnehin).
_RAHMEN = ('<!doctype html><html lang="de"><meta charset="utf-8">'
           '<meta name="viewport" content="width=device-width, initial-scale=1">'
           '<title>{titel}</title><body style="font-family:system-ui;background:#0b1020;color:#eef3ff;'
           'max-width:30rem;margin:2.5rem auto;padding:0 1rem;line-height:1.5">'
           '<style>input,button{{font:inherit;font-size:17px;padding:10px 12px;border-radius:10px;'
           'border:1px solid rgba(255,255,255,.2);background:rgba(255,255,255,.07);color:#eef3ff}}'
           'button{{background:#2dd4bf;color:#0b1020;border:0;font-weight:600}}a{{color:#7dd3fc}}</style>'
           '{inhalt}</body></html>')


def _code_gruppen(code):
    """VDOM6VZQUOBBXZ2N -> VDOM 6VZQ UOBB XZ2N: so tippt man es fehlerfrei ab.
    Die Leerzeichen entfernt der Dienst beim Koppeln wieder."""
    return " ".join(code[i:i + 4] for i in range(0, len(code), 4))


def build_app(security_config=None):
    from flask import Flask, jsonify, request, send_file, Response, g
    from security import Security, COOKIE, LOGIN_COOKIE, fehlerantwort
    import html

    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = MAX_BODY
    if security_config is not None:
        if security_config.get("TESTING") is not True:
            raise RuntimeError("Authentication overrides are only supported for synthetic tests")
        app.config.update(security_config)
    access = Security(app)
    app.extensions["mathcraft_security"] = access

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            token, status = access.login()
            if not token:
                meldung = {401: "Das Passwort stimmt nicht.",
                           429: "Zu viele Versuche. Bitte eine Viertelstunde warten."}.get(
                    status, "Die Anmeldung wurde abgelehnt. Bitte die Anmeldeseite neu öffnen.")
                return fehlerantwort(meldung, status, knopf="Noch einmal anmelden")
            response = Response(status=303, headers={"Location": "/eltern"})
            response.set_cookie(COOKIE, token, secure=True, httponly=True, samesite="Strict", max_age=8*3600, path="/")
            response.delete_cookie(LOGIN_COOKIE, secure=True, httponly=True, samesite="Strict", path="/")
            return response
        if not access.limit("login-form:" + request.remote_addr, 20, 60):
            return jsonify(error="Bitte kurz warten"), 429
        token = access.login_form()
        inhalt = ('<h1 style="font-size:24px">MathCraft · Elternzugang</h1><form method="post" action="/login">'
                  f'<input type="hidden" name="csrf" value="{html.escape(token, quote=True)}">'
                  '<label>Elternpasswort<br><input type="password" name="password" required '
                  'autocomplete="current-password" style="width:100%;box-sizing:border-box;margin:6px 0 12px"></label>'
                  '<button style="width:100%">Anmelden</button></form>')
        response = Response(_RAHMEN.format(titel="MathCraft Elternzugang", inhalt=inhalt), mimetype="text/html")
        response.set_cookie(LOGIN_COOKIE, token, secure=True, httponly=True, samesite="Strict", max_age=600, path="/")
        return response

    @app.post("/logout")
    def logout():
        with access.connect() as db:
            db.execute("DELETE FROM sessions WHERE digest=?", (g.parent_session["digest"],))
        response = Response(status=303, headers={"Location": "/login"})
        response.delete_cookie(COOKIE, secure=True, httponly=True, samesite="Strict", path="/")
        return response

    @app.post("/device/pair-code")
    def pair_code():
        try:
            code = access.pair_code(request.form.get("dev", ""), request.form.get("paid") == "1")
        except ValueError:
            return jsonify(error="Ungültige Gerätekennung"), 400
        inhalt = ('<h1 style="font-size:24px">📱 Gerät verbinden</h1>'
                  '<p>Diesen Code in der App unter <b>Einstellungen ▸ Lernstand für die Elternseite</b> '
                  'eintippen und <b>„Gerät sicher verbinden“</b> drücken.</p>'
                  f'<p style="font:600 30px ui-monospace,monospace;letter-spacing:2px;background:rgba(255,255,255,.07);'
                  f'border-radius:12px;padding:16px;text-align:center" id="code">{html.escape(_code_gruppen(code))}</p>'
                  '<p style="color:#9fb0d0;font-size:14px">Er gilt fünf Minuten und nur für dieses eine Gerät. '
                  'Abgelaufen? Einfach einen neuen erstellen.</p>'
                  '<p><a href="/eltern#koppeln">Zurück zur Elternseite</a></p>')
        return Response(_RAHMEN.format(titel="Gerät verbinden", inhalt=inhalt), mimetype="text/html")

    @app.post("/device/revoke")
    def revoke_device():
        dev = request.form.get("dev", "")
        if not SP.DEV_RE.fullmatch(dev):
            return jsonify(error="Ungültige Gerätekennung"), 400
        with access.connect() as db:
            db.execute("DELETE FROM devices WHERE dev=?", (dev,))
            db.execute("DELETE FROM pairings WHERE dev=?", (dev,))
        return Response(status=303, headers={"Location": "/eltern"})

    @app.post("/pair")
    def pair():
        data = request.get_json(silent=True)
        if not isinstance(data, dict) or request.content_length is None or request.content_length > 4096:
            return jsonify(error="Ungültige Verbindungsanfrage"), 400
        result, status = access.pair(data)
        return jsonify(result or {"error": "Verbindungs-Code abgelehnt"}), status

    def vom_emulator():
        return bool(_EMULATOR_RE.search(request.headers.get("User-Agent", "")))

    @app.get("/health")
    def health():
        return jsonify(ok=True, dienst="mathcraft")

    @app.post("/sync")
    def sync():
        """Ereignisse vom Handy annehmen, Elternwünsche zurückgeben.

        Der Rumpf wird nach Prüfung der gerätespezifischen Signatur gelesen.
        CORS-Vorabfragen erlauben ausschließlich die freigegebenen App-Herkünfte.
        """
        if vom_emulator():
            return jsonify(error="Emulatoren melden nichts"), 403
        roh = request.get_data(cache=False)
        if len(roh) > MAX_BODY:
            return jsonify(error="Ladung zu groß"), 413
        try:
            d = json.loads(roh.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return jsonify(error="kein lesbares JSON"), 400
        if not isinstance(d, dict):
            return jsonify(error="kein Objekt"), 400

        dev = d.get("dev")
        if dev != g.device["dev"]:
            return jsonify(error="Dieses Gerät darf nur den eigenen Lernstand übertragen"), 403
        ereignisse = d.get("ev")
        if not isinstance(ereignisse, list):
            ereignisse = []
        # Spielername (Elternwunsch 02.09.2026): ein Sync-Metadatum neben den
        # Ereignissen, kein Ereignisfeld — die Säuberung übernimmt speicher.py.
        kreis, klar = kreis_oder_allein(dev)
        with SP.im_kreis(kreis):
            try:
                ack, neu = SP.schreibe(dev, ereignisse, d.get("stats"),
                                        int(time.time() * 1000), d.get("name"))
            except ValueError as e:
                return jsonify(error=str(e)), 400
            if not klar:        # angenommen ist es; Plan und Wünsche behält die App, bis es wieder geht
                return jsonify(ok=True, ack=ack, neu=neu)
            return sync_antwort(ack, neu, d.get("mehr"))

    def kreis_oder_allein(dev):
        """(Kreis des Geräts, True). Ist ein Lernstand unlesbar, darf keine Übertragung
        scheitern — aber auch nichts beim falschen Kind landen: dann (Gerät allein, False)."""
        import kinder
        try:
            return kinder.kreis_von(access.home, dev), True
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            print(f"Zuordnung der Kinder gescheitert: {type(e).__name__}", flush=True)
            return SP.Kreis("g" + dev, frozenset([dev])), False

    def sync_antwort(ack, neu, mehr):
        """Wünsche und Plan dieses Kindes; läuft in seinem Kreis."""
        import lehrer as L
        # Der Tutor plant nach einer Übertragung selbst (Elternwunsch 23.11.2026),
        # aber nur, wenn es sich lohnt (L.faellig) und höchstens L.AUTO_MAX_TAG-mal
        # in 24 Stunden (L._auto_frei) — ein Gerät kann die Kosten nicht hochtreiben.
        # Er läuft im Hintergrund; diese Antwort trägt noch den bisherigen Plan.
        # Kommt der Verlauf in Häppchen ("mehr": es folgen weitere), wartet er
        # auf das letzte, statt auf einem halben Verlauf zu planen.
        if neu and not mehr:
            L.vielleicht_nachdenken()

        # Die Check-Anforderung geht nur hinaus, solange sie offen ist — nach
        # den Ergebnissen aller Geräte. So entscheidet eine Stelle, wann sie
        # erledigt ist, und ein zweites oder neu gekoppeltes Gerät bekommt
        # keinen Check angeboten, den das Kind längst gemacht hat.
        # Ein beschädigter Plan darf keine Übertragung scheitern lassen: Ohne
        # Bestätigung liefe der Puffer der App voll, und Ereignisse gingen verloren.
        plan = L.lies_plan() or {}
        try:
            offen = L.offene_anforderung(plan, SP.alle_ereignisse())
            anforderung = ({"t": int(offen["t"]), "bereiche": [str(b) for b in offen.get("bereiche") or []]}
                           if offen else None)
        except (AttributeError, TypeError, ValueError, KeyError):
            anforderung = None
        return jsonify(ok=True, ack=ack, neu=neu, wishes=SP.wuensche_lesen(),
                       plan=plan.get("plan") or [], denkcheck=anforderung)

    @app.post("/stand")
    def stand():
        """Gemeinsamer Lernstand (1.27): Stand des Geräts aufnehmen, gemeinsamen zurückgeben.

        Signiert wie /sync. Geteilt wird nur zwischen Geräten mit demselben
        Spielernamen; ein Gerät liefert ausschließlich seinen eigenen Stand.
        Ein avatar-Feld wird weder gelesen noch zurückgegeben (Z1).
        """
        import abgleich
        if vom_emulator():
            return jsonify(error="Emulatoren melden nichts"), 403
        roh = request.get_data(cache=False)
        if len(roh) > MAX_BODY:
            return jsonify(error="Ladung zu groß"), 413
        try:
            d = json.loads(roh.decode("utf-8"))
        except (ValueError, UnicodeDecodeError, RecursionError):
            return jsonify(error="kein lesbares JSON"), 400
        if not isinstance(d, dict):
            return jsonify(error="kein Objekt"), 400
        if d.get("dev") != g.device["dev"]:
            return jsonify(error="Dieses Gerät darf nur den eigenen Lernstand übertragen"), 403
        if g.device["dev"] in SP.ignorierte():
            return jsonify(error="nicht mitgezählt"), 409
        try:
            antwort = abgleich.stand_aufnehmen(access.home, d)
        except abgleich.NameFehlt:
            return jsonify(error="Spielername fehlt"), 409
        except abgleich.AnderesKind:
            return jsonify(error="Dieses Gerät gehört zu einem anderen Kind", grund="kind"), 409
        except (ValueError, TypeError, OverflowError, RecursionError, AttributeError, KeyError):
            return jsonify(error="Meldung unbrauchbar"), 400
        except (OSError, RuntimeError):
            return jsonify(error="gemeinsamer Stand nicht verfügbar"), 500
        return jsonify(ok=True, **antwort)

    @app.post("/konto")
    def konto():
        """Bonuszeit: Lernzeit melden und Kontostand holen; mit minuten/anfrage einlösen.

        Signiert wie /sync, und immer nur das Konto des Kindes, zu dem dieses
        Gerät gehört. konto null heißt: nicht eingerichtet, die App zeigt dann
        nur die gelernten Minuten."""
        import bildschirmzeit as B
        import kinder
        if vom_emulator():
            return jsonify(error="Emulatoren melden nichts"), 403
        d = request.get_json(force=True, silent=True)
        dev = g.device["dev"]
        if not isinstance(d, dict) or d.get("dev") != dev:
            return jsonify(error="unbrauchbare Anfrage"), 400
        if dev in SP.ignorierte():
            return jsonify(error="nicht mitgezählt"), 409
        try:
            bestand = kinder.bestand_von(access.home, dev)
        except (OSError, ValueError, KeyError, TypeError):
            return jsonify(error="gemeinsamer Stand nicht verfügbar"), 500
        if bestand is None:
            return jsonify(ok=True, konto=None)
        try:
            if "anfrage" in d:
                stand = B.einloesen(access.home, bestand, d.get("minuten"), d["anfrage"])
            else:
                stand = B.melden(access.home, bestand)
        except ValueError:
            return jsonify(error="unbrauchbare Anfrage"), 400
        except B.Abgelehnt as e:
            return jsonify(error=str(e), grund="konto"), 409
        except B.Weg as e:
            print(f"Bonuszeit-Konto nicht erreichbar: {e}", flush=True)
            return jsonify(error="Konto nicht erreichbar"), 503
        return jsonify(ok=True, konto=stand)

    def kreis_der_eltern():
        """Das Kind, das auf der Elternseite gewählt ist. Wirft ValueError, wenn es unklar ist."""
        import kinder
        return kinder.kreis_gewaehlt(access.home, (request.form.get("spieler") or "").strip())

    def zur_elternseite():
        dev = (request.form.get("spieler") or "").strip()
        return Response(status=303, headers={"Location": "/eltern" + ("?" + urlencode({"spieler": dev}) if dev else "")})

    @app.post("/tutor")
    def tutor():
        """Den Tutor von Hand anstoßen — für die Elternseite und zum Ausprobieren."""
        import lehrer as L
        try:
            kreis = kreis_der_eltern()
        except ValueError as e:
            return jsonify(error=str(e)), 400
        with SP.im_kreis(kreis):
            p, log = L.denk_nach()
        if not p:
            return jsonify(ok=False, grund=" | ".join(log)), 200
        return jsonify(ok=True, entscheidungen=len(p["plan"]), ms=p["ms"])

    @app.get("/zaehlstand")
    def zaehlstand():
        """Die Gegenprobe aus Z1: was die Geräte gezählt haben gegen das, was hier liegt."""
        return jsonify(SP.zaehlstand())

    @app.post("/erklaer")
    def erklaer():
        """Z6: eine geprüfte Erklärung an einem gleichartigen Beispiel.

        Die App schickt nur Paket und Aufgabennummer — den Text schlägt der
        Dienst selbst nach. So verlässt nichts über das Kind das Gerät, und
        der Schlüssel bleibt hier.

        Geantwortet wird strömend, eine JSON-Zeile je Häppchen. Sonst säße das
        Kind sechs Sekunden vor einem leeren Feld; so steht das erste Wort nach
        gut zwei da. Das Beispiel ist zu diesem Zeitpunkt schon nachgerechnet.
        """
        from flask import stream_with_context
        import erklaerer as E
        try:
            d = json.loads(request.get_data(cache=False)[:4096].decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return jsonify(error="kein lesbares JSON"), 400
        if not isinstance(d, dict):
            return jsonify(error="kein Objekt"), 400

        unit = str(d.get("u") or "")[:80]
        try:
            index = int(d.get("i"))
        except (TypeError, ValueError):
            return jsonify(error="keine Aufgabennummer"), 400

        def zeilen():
            # "weg" ist kein Fehler für die App: Sie fällt still auf den festen
            # Tipp zurück. Ein Kind soll keine Fehlermeldung zu sehen bekommen.
            for art, wert in E.erklaere_stream(unit, index):
                yield json.dumps({"t": art, "v": wert}, ensure_ascii=False) + "\n"

        return Response(stream_with_context(zeilen()),
                        mimetype="application/x-ndjson",
                        headers={"Cache-Control": "no-cache",
                                 "X-Accel-Buffering": "no"})

    @app.post("/tutor-jetzt")
    def tutor_jetzt():
        """Der Knopf auf der Elternseite. Danach zurück zur Seite."""
        import lehrer as L
        try:
            kreis = kreis_der_eltern()
        except ValueError as e:
            return jsonify(error=str(e)), 400
        try:
            with SP.im_kreis(kreis):
                L.denk_nach()
        except Exception as e:
            print(f"Tutor gescheitert: {type(e).__name__}")
        return zur_elternseite()

    @app.get("/eltern")
    def eltern():
        import eltern as E
        page = E.seite(spieler=request.args.get("spieler"), home=access.home)
        token = html.escape(g.parent_session["csrf"], quote=True)
        page = re.sub(r'(<form\b[^>]*method="post"[^>]*>)',
                      lambda m: m.group(1) + f'<input type="hidden" name="csrf" value="{token}">', page)
        page = page.replace('onchange="this.form.submit()"', '')
        page = page.replace('</select>', '</select><button type="submit">Ansicht wählen</button>')
        bekannte = [(x["dev"], x["name"],
                     time.strftime("%d.%m.%Y", time.localtime(x["zuletzt"] / 1000)) if x["zuletzt"] else "")
                    for x in sorted(SP.geraetestand(), key=lambda x: -x["zuletzt"]) if x["gezaehlt"]]
        panel = access.parent_panel(g.parent_session["csrf"], bekannte)
        if '</body>' in page:
            page = page.replace('</body>', panel + '</body>')
        else:
            page = page.replace('</html>', panel + '</html>')
        return Response(page, mimetype="text/html")

    @app.post("/wunsch")
    def wunsch():
        """Einen Elternwunsch setzen oder zurücknehmen (Z4).

        Danach zurück auf die Seite statt eine Antwort auszugeben: Sonst
        wiederholt ein Neuladen im Browser die Eingabe.
        """
        import curriculum as C
        ziel = (request.form.get("ziel") or "").strip()
        kennung = (request.form.get("id") or "").strip()
        art = (request.form.get("art") or "").strip()

        bekannt = ({s["id"] for s in C.SKILLS} if ziel == "skill"
                   else {a["id"] for a in C.AREAS} if ziel == "bereich" else set())
        if kennung not in bekannt:
            return jsonify(error="unbekanntes Ziel"), 400

        try:
            with SP.im_kreis(kreis_der_eltern()):
                if art == "weg":
                    SP.wunsch_loeschen(ziel, kennung)
                else:
                    SP.wunsch_setzen(ziel, kennung, art, int(time.time() * 1000))
        except ValueError as e:
            return jsonify(error=str(e)), 400
        return zur_elternseite()

    @app.post("/geraet")
    def geraet():
        """Ein Gerät aus der Auswertung nehmen oder wieder hereinholen.

        Gelöscht wird dabei nichts — ein Testlauf soll die Zahlen des Kindes
        nicht verfälschen, aber wer sich vertut, soll ihn zurückholen können.
        """
        dev = (request.form.get("dev") or "").strip()
        art = (request.form.get("art") or "").strip()
        if art not in ("aus", "ein"):
            return jsonify(error="unbekannte Anweisung"), 400
        try:
            SP.ignoriert_setzen(dev, art == "aus")
        except ValueError as e:
            return jsonify(error=str(e)), 400
        return Response(status=303, headers={"Location": "/eltern#technik"})

    @app.post("/elternbogen")
    def elternbogen():
        """Den Beobachtungsbogen der Eltern ablegen (V3/G4).

        Streng: genau das gewählte Gerät, die neun Aussagen und der CSRF-
        Schlüssel — kein Feld mehr, keines weniger, jeder Wert 1 bis 4. Was
        sonst ankäme, wäre kein Bogen von dieser Seite.
        """
        dev = (request.form.get("dev") or "").strip()
        erlaubt = {"dev", "csrf", *SP.BOGEN_SCHLUESSEL}
        if not SP.DEV_RE.fullmatch(dev) or set(request.form) - erlaubt:
            return jsonify(error="unbrauchbarer Bogen"), 400
        werte = {}
        for k in SP.BOGEN_SCHLUESSEL:
            roh = request.form.getlist(k)
            if len(roh) != 1 or not re.fullmatch(r"[1-4]", roh[0]):
                return jsonify(error="unbrauchbarer Bogen"), 400
            werte[k] = int(roh[0])
        try:
            SP.elternbogen_speichern(dev, werte, int(time.time() * 1000))
        except ValueError as e:
            return jsonify(error=str(e)), 400
        # Mit dem gewählten Kind zurück, sonst zeigt die Seite bei mehreren
        # Geräten wieder das Standardgerät statt des gerade gespeicherten Bogens.
        ziel = "/eltern?" + urlencode({"spieler": dev}) + "#elternbogen" if dev else "/eltern#elternbogen"
        return Response(status=303, headers={"Location": ziel})

    @app.get("/version")
    def version():
        info = version_info(geraet_von(request))
        if not info:
            return jsonify(error="noch keine APK gebaut"), 404
        return jsonify(info)

    @app.get("/audio/<stimme>/<datei>")
    def audio(stimme, datei):
        """Eine vorproduzierte Vorlese-Aufnahme (A, siehe build/tts_erzeugen.py).

        Nur [a-z]+ als Stimme und ein 8-stelliger Hex-Wert als Kennung sind
        gültig — alles andere (insbesondere ein Pfadangriff über "..") wird
        abgewiesen, bevor daraus ein Dateipfad gebaut wird.
        """
        if not _STIMME_RE.match(stimme):
            return jsonify(error="unbekannte Stimme"), 400
        m = _CLIP_RE.match(datei)
        if not m:
            return jsonify(error="unbekannte Kennung"), 400
        pfad = AUDIO_DIR / stimme / f"{m.group(1)}.opus"
        if not pfad.is_file():
            return jsonify(error="kein Klang vorhanden"), 404
        resp = send_file(pfad, mimetype="audio/ogg")
        # Inhaltsadressiert: derselbe Text ergibt immer dieselbe Kennung und
        # denselben Klang — der Browser darf ihn für immer behalten.
        resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return resp

    @app.get("/app.apk")
    def apk():
        _, datei, name = kanal(geraet_von(request))
        if not datei.exists():
            return jsonify(error="keine APK vorhanden"), 404
        # as_attachment sorgt dafür, dass Android die Datei herunterlädt und
        # anschließend zum Installieren anbietet, statt sie anzuzeigen.
        return send_file(datei, as_attachment=True, download_name=name,
                         mimetype="application/vnd.android.package-archive")

    @app.get("/")
    def start():
        info = version_info()
        stand = (f"<p>Bereit: <b>Version {html.escape(str(info['versionName']))}</b> "
                 f"(Code {info['versionCode']}, {info['size']/1024/1024:.1f} MB)</p>"
                 f"<p>{html.escape(str(info.get('notes','')))}</p>") if info else \
                "<p>Noch keine APK gebaut — <code>build/android.sh</code> laufen lassen.</p>"
        return Response(f"""<!doctype html><html lang=de><meta charset=utf-8>
          <title>MathCraft-Dienst</title>
          <style>body{{font-family:system-ui;background:#0b1020;color:#eef3ff;
            max-width:34rem;margin:3rem auto;padding:0 1rem;line-height:1.5}}
            a{{color:#25d0c0}} code{{background:#1b2340;padding:.1rem .3rem;border-radius:.2rem}}</style>
          <h1>MathCraft</h1>{stand}
          <p><a href="/app.apk">MathCraft.apk herunterladen</a></p>
          <p><a href="/eltern">Zur Elternseite</a> — was das Kind geübt hat, was sitzt
          und was hakt.</p>
          <p style="color:#94a6c8;font-size:.9rem">Dieser Dienst läuft nur im
          Heimnetz. In der App: Einstellungen ▸ Update.</p>""", mimetype="text/html")

    return app


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8790)
    ap.add_argument("--host", default="127.0.0.1")
    a = ap.parse_args()

    info = version_info()
    print(f"MathCraft Entwicklungs-HTTP auf http://{a.host}:{a.port}")
    print(f"  Bereit: Version {info['versionName']} (Code {info['versionCode']})"
          if info else "  Noch keine APK gebaut.")
    print("  Private Funktionen nur über den HTTPS-Produktionsdienst auf Port 8792.")

    try:
        from flask import Flask  # noqa: F401
    except ImportError:
        sys.exit("Flask fehlt:  .venv/bin/pip install flask")

    build_app().run(host=a.host, port=a.port, threaded=True)


if __name__ == "__main__":
    main()
