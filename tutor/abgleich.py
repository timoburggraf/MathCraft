# -*- coding: utf-8 -*-
"""Gemeinsamer Lernstand für mehrere Geräte desselben Kindes (Fassung 1.27).

Erik lernt auf dem Handy und auf dem Tablet. Jedes Gerät schickt seinen Stand
(POST /stand), dieser Rechner führt ihn mit dem gemeinsamen Stand zusammen und
schickt das Ergebnis zurück. Gelernt wird weiter offline; zusammengeführt wird,
sobald ein Gerät zu Hause im WLAN ist. Vorbild: VokabelQuest dienst/abgleich.py.

Wer sich einen Stand teilt: gekoppelte Geräte mit demselben Spielernamen
(getrimmt, Groß/Klein egal). Nichts, was auf einem Gerät erarbeitet wurde,
darf verloren gehen — auch nicht, wenn auf beiden ohne WLAN gelernt wurde.

  Fertigkeiten       die zuletzt geübte Fassung gewinnt (Zeitstempel t); beim
                     ersten Abgleich eines Geräts die höhere Stufe; richtig/
                     falsch-Zähler: der größere Wert; h (letzte Antworten)
                     vom Sieger
  Pakete (units)     Sterne, Durchgänge, "sofort", Pause: der größere Wert
  Abzeichen          zusammengelegt
  XP, Zähler         addiert: Jedes Gerät zählt, was es selbst erarbeitet hat
                     ("eigen"), der Rechner summiert über alle Geräte. Die
                     Eigenzähler steigen nur — eine doppelt eintreffende oder
                     verlorene Antwort kann deshalb nichts doppelt zählen.
  Tagesziel          Summe der heutigen Eigenzähler aller Geräte
  Serie              aus den Lerntagen aller Geräte neu berechnet
  checkBoden         je Disziplin der höhere Boden
  Denk-Check         Läufe vereinigt (nach start), benutzte Aufgaben vereinigt
  Einstellungen      die zuletzt an einem Gerät geänderte Fassung
  Lernzeit           je Gerät und Tag der größte gemeldete Wert ("zeit",
                     Sekunden); das Zeitkonto zählt alle Geräte zusammen
  Missionen          Bits je Tag, per ODER vereinigt

Bewusst nicht dabei und nie angenommen: der Würfelfuchs-Name (avatar, bleibt
strikt lokal, Z1) — dieses Modul kennt kein solches Feld.

Alles hier ist reine Datenlogik ohne Flask, damit es sich direkt testen lässt
(build/abgleich_test.py). Die Ablage unter MC_STATE_HOME steht unten.
"""
import copy
import datetime as dt
import fcntl
import hashlib
import json
import math
import os
import re
import threading
from pathlib import Path

import speicher as SP

ZAEHLER = ("xp", "packs", "answers", "correct", "knobel", "check")
MAX_SERIE = 400                 # so viele Tage reicht eine gemeldete Serie zurück
MAX_L = 5                       # höchste Fertigkeitsstufe (wie MAX_L in der App)
MAX_STERNE = 3
MAX_H = 12                      # so viele letzte Antworten je Fertigkeit
PAUSE_MAX_TAGE = 30
DC_LAEUFE_MAX = 10
DC_BENUTZT_MAX = 600
DC_LAUF_MAX_ZEICHEN = 50_000    # ein einzelner Lauf darf nicht beliebig groß sein
WISHES_DONE_MAX = 200
BODEN_MIN, BODEN_MAX = 1, 8
MAX_ID = 80                     # längere Schlüssel (Fertigkeit, Paket) werden verworfen
TAG_MS = 86_400_000
DEV_RE = re.compile(r"[0-9a-f]{8,32}\Z")
MAX_SICHERUNG_ERST = 30
TAG_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")
TAG_SEKUNDEN = 86_400
ZEIT_TAGE_MAX = 400             # Lernzeit je Gerät
MISSION_TAGE_MAX = 800
MISSION_BITS = 7                # drei Aufgaben je Tag
ZEIT_ANDERE_TAGE = 3            # so viele Tage fremder Lernzeit gehen an ein Gerät zurück
KONTO = {"block": 15, "bonus": 30, "deckel": 60}     # Minuten; dieselben Werte wie in der App


class StandFehler(ValueError):
    """Meldung unbrauchbar -> 400 (ValueError, damit sie ohnehin als 400 endet)."""


class NameFehlt(StandFehler):
    """Ohne Spielernamen kein Abgleich -> 409."""


class AnderesKind(Exception):
    """Das Gerät gehört schon zum Stand eines anderen Kindes -> 409."""


class NichtMitgezaehlt(Exception):
    """Gerät ist auf der Elternseite ausgeblendet -> 409."""


SUMME_MAX = 1e12          # Summen der Eigenanteile bleiben endlich (zwei Geräte mit je 1e308 ergäben inf)
ANZAHL_MAX = {"skills": 3000, "units": 3000, "badges": 200, "checkBoden": 100}


def _deckeln(x, n):
    """Höchstens n Einträge (Liste oder Objekt) — schützt vor einem Bestand, der über Meldungen wächst."""
    if isinstance(x, dict):
        return dict(list(x.items())[:n]) if len(x) > n else x
    if isinstance(x, list):
        return x[:n]
    return x

def _zahl(v, std=0):
    """Nur endliche Zahlen. inf/NaN landeten sonst als "Infinity" in der
    Antwort, an der JSON.parse in der App scheitert — der Abgleich stünde
    dann auf allen Geräten still."""
    ok = isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
    return v if ok else std


def _zeit(v, jetzt_ms):
    """Zeitstempel nie in der Zukunft: Eine falsch gestellte Uhr würde sonst
    jede spätere echte Übung dieser Fertigkeit ausstechen."""
    return min(max(0, _zahl(v)), jetzt_ms)


def _int(v, std=0, lo=0, hi=None):
    n = int(_zahl(v, std))
    n = max(lo, n)
    return min(hi, n) if hi is not None else n


def _obj(v):
    return v if isinstance(v, dict) else {}


def _liste(v):
    return v if isinstance(v, list) else []


def _schluessel(k):
    return isinstance(k, str) and 0 < len(k) <= MAX_ID


def gruppe(name):
    """Gleicher Spielername -> gleiche Gruppe: gesäubert, getrimmt, casefold."""
    return SP.saeubere_name(name).strip().casefold()


def leer():
    return {"zentral": None, "geraete": {}, "lerntage": [], "rev": 0}


def _zentral_leer():
    return {"skills": {}, "units": {}, "badges": [], "lastUnitId": "", "aktiv": 0,
            "einst": None, "einst_zeit": 0, "checkBoden": {}, "bestCombo": 0,
            "denkcheck": {"laeufe": [], "benutzt": []}, "wishesDone": [], "missionen": {}}


# ------------------------------------------------------------ einzelne Teile

def _skill(x, jetzt_ms):
    x = _obj(x)
    h = [v for v in _liste(x.get("h")) if type(v) is int and v in (0, 1)]
    return {"l": _int(x.get("l"), 0, 0, MAX_L),
            "d": min(max(0, _zahl(x.get("d"))), jetzt_ms + 22 * TAG_MS),
            "c": _int(x.get("c")), "w": _int(x.get("w")),
            "h": h[-MAX_H:], "t": _zeit(x.get("t"), jetzt_ms)}


def _unit(x, jetzt_ms):
    x = _obj(x)
    rev = x.get("rev")
    return {"stars": _int(x.get("stars"), 0, 0, MAX_STERNE), "plays": _int(x.get("plays")),
            "sofort": _int(x.get("sofort")),
            "pausiertBis": min(max(0, _zahl(x.get("pausiertBis"))), jetzt_ms + PAUSE_MAX_TAGE * TAG_MS),
            "rev": rev[:40] if isinstance(rev, str) else ""}


def _zusammen(sieger, a, b):
    neu = dict(sieger)
    neu["c"] = max(a["c"], b["c"])
    neu["w"] = max(a["w"], b["w"])
    return neu


def _juenger(a, b):
    """Die zuletzt geübte Fassung; bei gleichem Zeitpunkt die höhere Stufe.
    Die Zähler richtig/falsch nehmen den größeren Wert beider Seiten; h kommt
    vom Sieger."""
    if a is None:
        return dict(b)
    if b is None:
        return dict(a)
    return _zusammen(a if (a["t"], a["l"]) >= (b["t"], b["l"]) else b, a, b)


def _hoeher(a, b):
    """Für ein Gerät beim ersten Abgleich: Es hat bei null angefangen, nicht
    beim gemeinsamen Stand. Seine niedrigere Stufe ist also kein Vergessen,
    sondern ein Neuanfang — die höhere Stufe bleibt (bei gleicher die jüngere)."""
    if a is None:
        return dict(b)
    if b is None:
        return dict(a)
    return _zusammen(a if (a["l"], a["t"]) >= (b["l"], b["t"]) else b, a, b)


def _unit_zusammen(a, b):
    """a: bisheriger Bestand, b: Meldung des Geräts.

    Sterne gelten nur für eine Paketfassung (rev). Hat das Gerät eine andere
    Fassung als der Bestand, hat es das Paket nach einem Inhaltswechsel neu
    angefangen (pruefeRevisionen() setzt dort die Sterne zurück) — dann gilt
    sein Eintrag, sonst höbe das Maximum die Rücksetzung sofort wieder auf
    (Gegenprüfung 29.11.). Ein leeres rev ist „noch nie gesehen“, kein Wechsel."""
    if a is None:
        return dict(b)
    if b is None:
        return dict(a)
    if a["rev"] and b["rev"] and a["rev"] != b["rev"]:
        return dict(b)
    rev = a["rev"] or b["rev"]
    return {"stars": max(a["stars"], b["stars"]), "plays": max(a["plays"], b["plays"]),
            "sofort": max(a["sofort"], b["sofort"]),
            "pausiertBis": max(a["pausiertBis"], b["pausiertBis"]), "rev": rev}


def _je_schluessel(alt, neu, fn):
    aus = {}
    for k in set(alt) | set(neu):
        aus[k] = fn(alt.get(k), neu.get(k))
    return aus


def _serie(tage):
    """Aktuelle Serie (Lauf bis zum letzten Lerntag) und längster Lauf."""
    if not tage:
        return 0, 0, 0
    tage = sorted(set(tage))
    laengster, lauf = 1, 1
    for vor, nach in zip(tage, tage[1:]):
        lauf = lauf + 1 if nach == vor + 1 else 1
        laengster = max(laengster, lauf)
    return tage[-1], lauf, laengster


def _json_ok(x, grenze):
    """True, wenn x ein endliches, nicht zu großes JSON ist (kein inf/NaN)."""
    try:
        return len(json.dumps(x, allow_nan=False)) < grenze
    except (ValueError, TypeError, RecursionError, OverflowError):
        return False


def _einst_sauber(einst):
    """Nur die vier Felder, die geteilt werden; sonst nichts (kein avatar)."""
    if not isinstance(einst, dict):
        return None
    aus = {}
    if isinstance(einst.get("settings"), dict):
        aus["settings"] = einst["settings"]
    for k in ("goal", "klasse", "einstieg"):
        if k in einst:
            aus[k] = _zahl(einst[k], 0)
    if not _json_ok(aus, 4000):
        return None
    return aus


def _lauf(x, jetzt_ms):
    """Ein Denk-Check-Lauf bleibt, wie die App ihn schrieb — nur Zeiten und
    Größe werden geprüft. Ohne endliches start ist er unbrauchbar."""
    if not isinstance(x, dict) or "start" not in x or _zahl(x.get("start"), None) is None:
        return None
    if not _json_ok(x, DC_LAUF_MAX_ZEICHEN):
        return None
    lauf = copy.deepcopy(x)
    lauf["start"] = _zeit(x.get("start"), jetzt_ms)
    lauf["fertig"] = _zeit(x.get("fertig"), jetzt_ms)
    return lauf


def _fortschritt(lauf):
    """Wie weit ein Denk-Check-Lauf ist: fertig, fertige Runden, Zahl der Antworten.

    Bei gleichem start ist es derselbe Lauf; es gewinnt der weiter gekommene.
    Nur „fertig“ zu vergleichen hielt einen unterbrochenen Lauf (fertig 0) für
    immer auf dem ersten gemeldeten Zwischenstand fest (Gegenprüfung 29.11.)."""
    runden = lauf.get("runde") if isinstance(lauf.get("runde"), dict) else {}
    fertige, antworten = 0, 0
    for r in runden.values():
        if not isinstance(r, dict):
            continue
        fertige += 1 if _zahl(r.get("fertig")) > 0 else 0
        for d in (r.get("dims") or {}).values() if isinstance(r.get("dims"), dict) else []:
            if isinstance(d, dict) and isinstance(d.get("folge"), list):
                antworten += len(d["folge"])
    return (1 if _zahl(lauf.get("fertig")) > 0 else 0, fertige, antworten)


def _laeufe(alt, neu, jetzt_ms):
    nach_start = {}
    for roh in list(alt) + [_lauf(x, jetzt_ms) for x in _liste(neu)]:
        if roh is None:
            continue
        s = roh["start"]
        if s not in nach_start or _fortschritt(roh) >= _fortschritt(nach_start[s]):
            nach_start[s] = roh
    return [nach_start[s] for s in sorted(nach_start)][-DC_LAEUFE_MAX:]


def _benutzt(alt, neu):
    aus = list(alt)
    vorhanden = set(aus)
    for v in _liste(neu):
        if isinstance(v, str) and len(v) <= 40 and v not in vorhanden:
            aus.append(v)
            vorhanden.add(v)
    return aus[-DC_BENUTZT_MAX:]


def _wunsch(x, jetzt_ms):
    x = _obj(x)
    ziel, kennung, t = x.get("ziel"), x.get("id"), _zahl(x.get("t"), None)
    if not (isinstance(ziel, str) and isinstance(kennung, str) and t is not None):
        return None
    if len(ziel) > 40 or len(kennung) > 40:
        return None
    return {"ziel": ziel, "id": kennung, "t": t}


def _wishes(alt, neu, jetzt_ms):
    aus = list(alt)
    vorhanden = {(w["ziel"], w["id"], w["t"]) for w in aus}
    for roh in _liste(neu):
        w = _wunsch(roh, jetzt_ms)
        if w and (w["ziel"], w["id"], w["t"]) not in vorhanden:
            aus.append(w)
            vorhanden.add((w["ziel"], w["id"], w["t"]))
    return aus[-WISHES_DONE_MAX:]


def _boden(alt, neu):
    aus = dict(alt)
    for k, v in _obj(neu).items():
        if not (isinstance(k, str) and 0 < len(k) <= 40):
            continue
        s = _int(v, 0, 0, BODEN_MAX)
        if s >= BODEN_MIN:
            aus[k] = max(aus.get(k, 0), s)
    return aus


def _je_tag(v, jetzt_ms, wert):
    """{"JJJJ-MM-TT": Zahl} aus einer Meldung: nur echte Kalendertage bis
    morgen und nur Werte, die nach dem Prüfen nicht 0 sind."""
    bis = (dt.date.fromtimestamp(jetzt_ms / 1000) + dt.timedelta(days=1)).isoformat()
    aus = {}
    for k, roh in _obj(v).items():
        if not (isinstance(k, str) and TAG_RE.match(k)) or k > bis:
            continue
        try:
            dt.date.fromisoformat(k)
        except ValueError:
            continue
        x = wert(roh)
        if x:
            aus[k] = x
    return aus


def _tage_zusammen(alt, neu, fn, n):
    """Je Tag fn(alt, neu); behalten werden die jüngsten n Tage."""
    aus = dict(_obj(alt))
    for k, x in neu.items():
        aus[k] = fn(aus.get(k, 0), x)
    return {k: aus[k] for k in sorted(aus)[-n:]}


def zeitkonto(bestand, tag):
    """Zeitkonto eines Tages: Lernminuten aller Geräte und die verdiente
    Zusatzzeit. geraete = Geräte, die an diesem Tag Lernzeit gemeldet haben."""
    werte = [_int(_obj(_obj(g).get("zeit")).get(tag), 0, 0, TAG_SEKUNDEN)
             for g in _obj(_obj(bestand).get("geraete")).values()]
    minuten = sum(werte) // 60
    verdient = min(KONTO["deckel"], minuten // KONTO["block"] * KONTO["bonus"])
    voll = verdient >= KONTO["deckel"]
    return {"tag": tag, "min": minuten, "verdient": verdient,
            "fehlt": 0 if voll else KONTO["block"] - minuten % KONTO["block"],
            "voll": voll, "geraete": sum(1 for s in werte if s)}


def _zeit_andere(b, gid):
    """Lernzeit der übrigen Geräte, für die jüngsten Tage, die bei ihnen vorkommen."""
    summe = {}
    for k, g in b["geraete"].items():
        if k != gid:
            for tag, s in _obj(g.get("zeit")).items():
                summe[tag] = summe.get(tag, 0) + s
    return {tag: summe[tag] for tag in sorted(summe)[-ZEIT_ANDERE_TAGE:]}


# ------------------------------------------------------------ Zusammenführen

def aufnehmen(bestand, m, jetzt_ms):
    """Nimmt die Meldung eines Geräts auf und liefert (bestand, antwort).

    bestand wird nicht verändert; zurück kommt ein neuer Bestand. antwort ist
    der gemeinsame Stand in der Form, die die App übernimmt."""
    if not isinstance(m, dict):
        raise StandFehler("keine Meldung")
    gid = m.get("dev")
    if not isinstance(gid, str) or not DEV_RE.match(gid):
        raise StandFehler("Gerät fehlt")
    stand = _obj(m.get("stand"))
    b = copy.deepcopy(bestand) if bestand else leer()
    z = b.get("zentral")
    erstmals_hier = gid not in b["geraete"]
    heute = jetzt_ms // TAG_MS               # wie today() in der App
    if z is None:
        z = _zentral_leer()

    # --- Fertigkeiten und Pakete
    eingang = {k: _skill(v, jetzt_ms) for k, v in _obj(stand.get("skills")).items() if _schluessel(k)}
    erst = bool(m.get("erst"))
    mehr_gelernt = len(eingang) > len(z["skills"])
    z["skills"] = _je_schluessel(z["skills"], eingang, _hoeher if erst else _juenger)
    units = {k: _unit(v, jetzt_ms) for k, v in _obj(stand.get("units")).items() if _schluessel(k)}
    z["units"] = _je_schluessel(z["units"], units, _unit_zusammen)
    badges = [x[:40] for x in _liste(stand.get("badges")) if isinstance(x, str) and x]
    z["badges"] = z["badges"] + [x for x in dict.fromkeys(badges) if x not in z["badges"]]

    # Weiterlernen: die Einheit des Geräts, das zuletzt geübt hat — ein frisches
    # Gerät ohne mehr Gelerntes beim ersten Abgleich verschiebt den Merker nicht.
    aktiv = _zeit(stand.get("aktiv"), jetzt_ms)
    letzte = stand.get("lastUnitId")
    if aktiv >= z["aktiv"] and isinstance(letzte, str) and (mehr_gelernt or not erst):
        z["lastUnitId"] = letzte[:MAX_ID]
    z["aktiv"] = max(z["aktiv"], aktiv)

    z["checkBoden"] = _boden(z["checkBoden"], stand.get("checkBoden"))
    dc = _obj(stand.get("denkcheck"))
    z["denkcheck"] = {"laeufe": _laeufe(z["denkcheck"]["laeufe"], dc.get("laeufe"), jetzt_ms),
                      "benutzt": _benutzt(z["denkcheck"]["benutzt"], dc.get("benutzt"))}
    z["wishesDone"] = _wishes(z["wishesDone"], stand.get("wishesDone"), jetzt_ms)
    z["bestCombo"] = max(z["bestCombo"], _int(stand.get("bestCombo")))
    missionen = _je_tag(m.get("missionen"), jetzt_ms, lambda v: _int(v) & MISSION_BITS)
    z["missionen"] = _tage_zusammen(z.get("missionen"), missionen, lambda x, y: x | y, MISSION_TAGE_MAX)

    # --- Einstellungen: zuletzt geändert gewinnt. Ein Gerät, das noch nie
    # abgeglichen hat, bringt nur dann seine Einstellungen mit, wenn es mehr
    # gelernt hat als der gemeinsame Stand (das alte Gerät, nicht das neue Tablet).
    einst = _einst_sauber(stand.get("einst"))
    if einst is not None:
        if z["einst"] is None or bool(m.get("einstGeaendert")) or (erst and mehr_gelernt):
            z["einst"] = einst
            z["einst_zeit"] = jetzt_ms

    # --- Zähler: je Gerät nur steigend, gemeinsam die Summe
    g = b["geraete"].setdefault(gid, {"eigen": {k: 0 for k in ZAEHLER}, "heute": {"tag": 0, "n": 0}})
    eigen = _obj(m.get("eigen"))
    for k in ZAEHLER:
        g["eigen"][k] = max(_zahl(g["eigen"].get(k)), max(0, _zahl(eigen.get(k))))
    heute_m = _obj(m.get("heute"))
    tag, n = _int(heute_m.get("tag"), 0, 0, heute + 1), _int(heute_m.get("n"))
    if tag > g["heute"]["tag"]:
        g["heute"] = {"tag": tag, "n": n}
    elif tag == g["heute"]["tag"]:
        g["heute"]["n"] = max(g["heute"]["n"], n)
    zeit = _je_tag(m.get("zeit"), jetzt_ms, lambda v: _int(v, 0, 0, TAG_SEKUNDEN))
    if zeit:
        g["zeit"] = _tage_zusammen(g.get("zeit"), zeit, max, ZEIT_TAGE_MAX)
    g["zuletzt"] = jetzt_ms
    g["fassung"] = str(_obj(m.get("fassung")).get("name") or "")[:20]

    # --- Serie aus den Lerntagen aller Geräte
    tage = set(b["lerntage"])
    letzter, serie = _int(stand.get("lastDay"), 0, 0, heute + 1), _int(stand.get("streak"), 0, 0, MAX_SERIE)
    if letzter and serie:
        tage.update(range(letzter - serie + 1, letzter + 1))
    b["lerntage"] = sorted(tage)
    b["best_gemeldet"] = max(_int(b.get("best_gemeldet")), _int(stand.get("bestStreak"), 0, 0, MAX_SERIE))

    for k, n in ANZAHL_MAX.items():
        if k in z:
            z[k] = _deckeln(z[k], n)
    b["zentral"] = z
    b["rev"] = _int(b.get("rev")) + 1
    return b, antwort(b, erstmals_hier, gid)


def antwort(b, erstmals_hier=False, gid=None):
    z = b["zentral"]
    summe = {k: min(SUMME_MAX, sum(_zahl(g["eigen"].get(k)) for g in b["geraete"].values())) for k in ZAEHLER}
    heute_tag = max((g["heute"]["tag"] for g in b["geraete"].values()), default=0)
    heute_n = sum(g["heute"]["n"] for g in b["geraete"].values() if g["heute"]["tag"] == heute_tag)
    letzter, serie, laengster = _serie(b["lerntage"])
    return {
        "rev": b["rev"],
        "geraete": len(b["geraete"]),
        "skills": z["skills"], "units": z["units"],
        "einst": z["einst"],
        "denkcheck": {"laeufe": z["denkcheck"]["laeufe"], "benutzt": z["denkcheck"]["benutzt"]},
        "wishesDone": z["wishesDone"],
        "missionen": z.get("missionen", {}),
        "zeitAndere": _zeit_andere(b, gid),
        "profile": {
            "xp": summe["xp"], "badges": z["badges"], "lastUnitId": z["lastUnitId"],
            "lastDay": letzter, "streak": serie,
            "bestStreak": max(laengster, _int(b.get("best_gemeldet"))),
            "todayDay": heute_tag, "todayCount": heute_n,
            "checkBoden": z["checkBoden"],
        },
        "stats": {**{k: summe[k] for k in ZAEHLER if k != "xp"}, "bestCombo": z["bestCombo"]},
    }


# ------------------------------------------------------------------- Ablage
#
#   MC_STATE_HOME/stand/<sha256(gruppe)>.json          gemeinsamer Stand je Spieler
#   MC_STATE_HOME/stand-sicherung/                     Erstmeldungen (höchstens 30)
#                                                      und Tagesstände
# Dateien 0600, Verzeichnisse 0700, Schreiben atomar (tmp + replace) unter Sperre.

_schloss = threading.Lock()


def _verzeichnis(pfad):
    pfad.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(pfad, 0o700)


def _sicher_schreiben(pfad, daten):
    tmp = pfad.with_name(pfad.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(json.dumps(daten, ensure_ascii=False, separators=(",", ":"), allow_nan=False))
    os.chmod(tmp, 0o600)
    tmp.replace(pfad)


def stand_lesen(pfad):
    try:
        return json.loads(Path(pfad).read_text("utf-8"))
    except FileNotFoundError:
        return leer()


def _zuordnen(ordner, gid, hash_, umbenannt):
    """(Datei, Bestand, Zieldatei) des Kindes, zu dem dieses Gerät gehört.

    Beim ersten Kontakt entscheidet der Spielername, danach die Bindung: Ein
    Gerät bleibt in dem Bestand, in dem seine Kennung steht. Meldet es sich
    unter einem anderen Namen, wird nichts angenommen — sonst flösse der Stand
    des einen Kindes in den des anderen (nachgestellt am 28.12.2026). Ausnahme:
    Die App sagt ausdrücklich, dass nur der Name wechselt (umbenannt), und
    niemand sonst heißt so.

    Ein umbenannter Bestand zieht in eine Datei um, die zu keinem Namen passt:
    Ein neues Gerät kommt dann weder unter dem alten noch unter dem neuen Namen
    hinein, sondern beginnt einen eigenen Stand. Lieber einmal getrennt als je
    vermischt. Heißt das Kind wieder wie am Anfang ("ur"), zieht er zurück.
    Ein unlesbarer fremder Bestand bricht ab; ohne ihn ist nichts zu beweisen."""
    ziel = ordner / f"{hash_}.json"
    bestand = stand_lesen(ziel)
    if bestand.get("zu", hash_) != hash_:       # Umzug nach einer Umbenennung abgebrochen: nachholen
        ziel.replace(ordner / f"{bestand['zu']}.json")
        bestand = leer()
    if gid in bestand["geraete"]:
        return ziel, bestand, ziel
    heimat = []
    for datei in sorted(ordner.glob("*.json")):
        if datei != ziel:
            b = stand_lesen(datei)
            if gid in b["geraete"]:
                heimat.append((datei, b))
    if not heimat:
        # Ein Stand mit Fortschritt, der gerade erst diesen Namen bekam, gehört nicht zu dem Kind, das schon so heißt.
        if umbenannt and ziel.exists():
            raise AnderesKind("Name vergeben")
        return ziel, bestand, ziel
    for datei, b in heimat:
        if b["geraete"][gid].get("name") == hash_:      # Umbenennung schon angenommen
            return datei, b, datei
    if not umbenannt or ziel.exists() or len(heimat) > 1:
        raise AnderesKind("Name vergeben" if umbenannt else "anderes Kind")
    datei, b = heimat[0]
    b.setdefault("ur", datei.stem)
    for g in b["geraete"].values():
        g.setdefault("name", b["ur"])      # die übrigen Geräte dürfen beim alten Namen bleiben
    fremd = hashlib.sha256(f"umbenannt:{b['ur']}:{gid}".encode("utf-8")).hexdigest()
    b["zu"] = hash_ if hash_ == b["ur"] else fremd      # steht im Bestand, falls der Umzug abbricht
    return datei, b, ordner / f"{b['zu']}.json"


def stand_aufnehmen(home, m, jetzt=None):
    """Prüft den Namen, führt die Meldung zusammen und schreibt den Bestand atomar.

    Vor dem ersten Kontakt eines Geräts wird seine Meldung unverändert
    abgelegt, außerdem der Bestand einmal am Tag — so lässt sich jeder
    Abgleich zurückverfolgen und notfalls rückgängig machen.
    Fehler: NameFehlt und AnderesKind (409); kaputte Meldung StandFehler/ValueError/TypeError/
    OverflowError/RecursionError (400, vor jedem Schreiben); ein unlesbarer
    Bestand wirft RuntimeError — nicht still neu anfangen."""
    if not isinstance(m, dict):
        raise StandFehler("keine Meldung")
    name = gruppe(m.get("name"))
    if not name:
        raise NameFehlt("Spielername fehlt")
    jetzt = jetzt or dt.datetime.now()
    jetzt_ms = int(jetzt.timestamp() * 1000)
    home = Path(home)
    hash_ = hashlib.sha256(name.encode("utf-8")).hexdigest()
    ordner, sicherung = home / "stand", home / "stand-sicherung"
    with _schloss:
        _verzeichnis(ordner)
        _verzeichnis(sicherung)
        sperre = os.open(ordner / ".sperre", os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(sperre, fcntl.LOCK_EX)
            try:
                datei, bestand, ziel = _zuordnen(ordner, str(m.get("dev")), hash_, m.get("umbenannt") is True)
            except (ValueError, KeyError, TypeError, AttributeError) as e:
                raise RuntimeError("gemeinsamer Stand unlesbar") from e
            neu, ergebnis = aufnehmen(bestand, m, jetzt_ms)   # prüft die Meldung vor jedem Schreiben
            gid = m["dev"]
            neu["geraete"][gid]["name"] = hash_
            stempel = jetzt.strftime("%Y-%m-%d_%H%M%S")
            if gid not in bestand.get("geraete", {}) \
                    and len(list(sicherung.glob("*_erstmeldung_*"))) < MAX_SICHERUNG_ERST:
                # Z1: der Würfelfuchs-Name verlässt das Gerät nie — auch nicht in eine Sicherung.
                _sicher_schreiben(sicherung / f"{stempel}_erstmeldung_{gid}.json",
                                  {k: v for k, v in m.items() if k != "avatar"})
            tages = sicherung / f"bestand_{datei.stem[:12]}_{jetzt:%Y-%m-%d}.json"
            if datei.exists() and not tages.exists():
                _sicher_schreiben(tages, bestand)
            _sicher_schreiben(datei, neu)
            if ziel != datei:
                datei.replace(ziel)
        finally:
            os.close(sperre)
    return ergebnis
