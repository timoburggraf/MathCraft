# -*- coding: utf-8 -*-
"""Brücke zum Bonuszeit-Konto, einem eigenen Dienst auf demselben Rechner.

1 Minute Lernen = 1 Minute Bildschirmzeit. Das Konto führt jener Dienst: MathCraft
meldet die Lernsekunden je Tag und reicht Kontostand und Einlösen weiter.

Eingerichtet wird es in MC_STATE_HOME/konto.json (nicht im Repo):
  {"url": "http://127.0.0.1:<Port>", "geraete": {"<Gerätekennung>": "<Schlüssel des Kindes>"}}
Ein eingetragenes Gerät genügt, die übrigen desselben Kindes gehören dazu. Ohne
diese Datei oder ohne den Dienst läuft MathCraft normal weiter.
"""
import http.client
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import abgleich

ANFRAGE_RE = re.compile(r"[a-z0-9]{8,40}")
URL_RE = re.compile(r"http://(127\.0\.0\.1|localhost):\d{2,5}")
FRIST = 4
TAG = 1440                  # Minuten: mehr auf einmal ergibt keinen Sinn
_oeffner = urllib.request.build_opener(urllib.request.ProxyHandler({}))     # nie über einen Proxy


class Abgelehnt(Exception):
    """Das Konto sagt nein; der Text ist für das Kind."""


class Weg(Exception):
    """Der Konto-Dienst antwortet nicht."""


def _adresse(home, bestand):
    """Adresse des Kontos dieses Kindes oder None. Zeigen die Geräte auf zwei Kinder, gilt keins."""
    try:
        d = json.loads((Path(home) / "konto.json").read_text("utf-8"))
        kinder = {d["geraete"][g] for g in bestand["geraete"] if g in d["geraete"]}
        if len(kinder) != 1 or not URL_RE.fullmatch(d["url"]):
            return None
        return d["url"] + "/konto/" + urllib.parse.quote(str(kinder.pop()), safe="")
    except FileNotFoundError:
        return None
    except (OSError, ValueError, KeyError, TypeError):
        print("Bonuszeit: konto.json ist unbrauchbar", flush=True)
        return None


def _hole(url, daten=None):
    kopf = {"Content-Type": "application/json"} if daten is not None else {}
    anfrage = urllib.request.Request(url, None if daten is None else json.dumps(daten).encode("utf-8"), kopf)
    try:
        with _oeffner.open(anfrage, timeout=FRIST) as a:
            return _sauber(json.loads(a.read(65536)))
    except urllib.error.HTTPError as e:
        if e.code == 409:
            try:
                text = json.loads(e.read(65536)).get("fehler")
            except (ValueError, AttributeError, OSError):
                text = None
            raise Abgelehnt(str(text or "Das geht gerade nicht.")[:200]) from None
        raise Weg(f"Antwort {e.code}") from None
    except (OSError, ValueError, TypeError, AttributeError, http.client.HTTPException) as e:
        raise Weg(type(e).__name__) from None


def _sauber(d):
    """Nur bekannte Felder in erwarteter Form weiterreichen. Ohne stand und herkunft hat
    ein anderes Programm auf diesem Port geantwortet."""
    n = lambda v: max(0, min(10**6, int(v))) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0
    if not isinstance(d, dict) or not isinstance(d.get("stand"), (int, float)) or not isinstance(d.get("herkunft"), dict):
        raise ValueError("kein Kontostand")
    letzte = d.get("letzte")
    if isinstance(letzte, dict):
        letzte = {"anfrage": str(letzte.get("anfrage"))[:40], "minuten": n(letzte.get("minuten")),
                  "zustand": str(letzte.get("zustand"))[:20]}
    else:
        letzte = None
    return {"stand": n(d["stand"]), "moeglich": min(TAG, n(d.get("heute_moeglich"))), "schritt": n(d.get("schritt")) or 5,
            "zurueck": n(d.get("gestern_zurueck")), "letzte": letzte}


def melden(home, bestand):
    """Lernzeit melden, Kontostand zurück. None: kein Konto eingerichtet. Wirft Weg."""
    url = _adresse(home, bestand)
    return _hole(url + "/lernzeit", {"quelle": "MathCraft", "tage": abgleich.lernsekunden(bestand)}) if url else None


def einloesen(home, bestand, minuten, anfrage):
    """Wirft ValueError (unbrauchbar), Abgelehnt oder Weg. Dieselbe Anfrage zweimal zieht nur einmal ab."""
    if isinstance(minuten, bool) or not isinstance(minuten, int) or not 1 <= minuten <= TAG \
            or not isinstance(anfrage, str) or not ANFRAGE_RE.fullmatch(anfrage):
        raise ValueError("unbrauchbar")
    url = _adresse(home, bestand)
    if not url:
        raise Abgelehnt("Für dich ist noch kein Konto eingerichtet.")
    melden(home, bestand)           # erst die jüngste Lernzeit gutschreiben
    return _hole(url + "/einloesen", {"minuten": minuten, "anfrage": anfrage})
