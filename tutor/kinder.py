# -*- coding: utf-8 -*-
"""Welches Gerät gehört zu welchem Kind?

Jedes Kind hat einen Kreis (speicher.Kreis): seine Geräte, seinen Tutorplan, seine
Elternwünsche. Maßgeblich ist der gemeinsame Lernstand (abgleich.py): Wer in einem
Bestand steht, gehört dazu. Jeder Bestand trägt dafür eine zufällige Kennung "kid",
die auch ein Umbenennen übersteht.

Beim ersten Mal übernimmt das Kind mit den meisten Antworten Plan und Wünsche von
früher, als es nur einen Satz für alle gab (kopiert, nicht verschoben: eine ältere
Fassung findet ihre Dateien weiter vor). Alte Geräte ohne Bestand werden dabei
einmal fest zugeordnet (kinder.json): nach Namen, ohne Namen dem einzigen Kind.
Hat ein noch nicht abgeglichenes Kind mehr Antworten als alle anderen, wartet das Erbe auf es.
Danach bleibt ein Gerät ohne Bestand für sich, bis es abgeglichen hat.
"""
import fcntl
import hashlib
import json
import os
import secrets
import shutil
import time
from contextlib import contextmanager
from pathlib import Path

import abgleich
import speicher as SP

WARTEN = 14 * 86400         # so lange hält ein still gewordenes Gerät das Erbe höchstens auf


@contextmanager
def _gesperrt(ordner):
    """Dieselbe Sperre wie stand_aufnehmen()."""
    with abgleich._schloss:
        sperre = os.open(ordner / ".sperre", os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(sperre, fcntl.LOCK_EX)
            yield
        finally:
            os.close(sperre)


def _hash(name):
    n = abgleich.gruppe(name)
    return hashlib.sha256(n.encode("utf-8")).hexdigest() if n else ""


def _eindeutig(bestaende):
    """Bis 1.28 konnte ein umbenanntes Gerät in zwei Beständen stehen: Es gilt der, in dem
    es sich zuletzt gemeldet hat. Aus den anderen (nur im Speicher) kommt es heraus."""
    for g in {g for b in bestaende for g in b["geraete"]}:
        da = sorted((b for b in bestaende if g in b["geraete"]), key=lambda b: abgleich._zahl(b["geraete"][g].get("zuletzt")))
        for b in da[:-1]:
            del b["geraete"][g]
    return bestaende


def _altlasten(home, bestaende):
    """Einmalig: alte Geräte und die früher gemeinsamen Dateien einem Kind zuordnen."""
    datei = home / "kinder.json"
    if datei.exists():
        d = json.loads(datei.read_text("utf-8"))
        return {k: v for k, v in d.items() if isinstance(v, str)}
    gebunden = {g for b in bestaende for g in b["geraete"]}
    weg = SP.ignorierte()
    alt, namenlos, fremd = {}, [], {}
    for dev in SP.geraete(alle=True):
        if dev in gebunden:
            continue
        h = _hash(SP.kopf(dev).get("name"))
        passend = [b for b in bestaende if h in b["namen"]]
        if len(passend) == 1:
            alt[dev] = passend[0]["kid"]
        elif not h:
            namenlos.append(dev)
        elif not passend:
            fremd.setdefault(h, set()).add(dev)

    def antworten(devs):
        return sum(1 for d in set(devs) - weg for e in SP.ereignisse_von(d) if e.get("e") == "a")
    wert = lambda b: antworten(set(b["geraete"]) | {d for d, k in alt.items() if k == b["kid"]})
    erbe = max(bestaende, key=wert)
    frisch = (time.time() - WARTEN) * 1000
    aktiv = [d for d in fremd.values() if any(abgleich._zahl(SP.kopf(x).get("zuletzt")) > frisch for x in d)]
    if any(antworten(d) > wert(erbe) for d in aktiv):
        print("Tutorplan je Kind: warte auf den ersten Abgleich des bisherigen Kindes", flush=True)
        return alt
    if len(bestaende) == 1:
        alt.update((d, erbe["kid"]) for d in namenlos)
    import lehrer as L
    with SP.im_kreis(SP.Kreis(erbe["kid"], frozenset())):
        for quelle in (SP.WUENSCHE, L.PLAN, L.AUTO_PROTOKOLL):
            ziel = SP.kreisdatei(quelle)
            if quelle.exists() and not ziel.exists():
                ziel.parent.mkdir(parents=True, exist_ok=True)
                halb = ziel.with_suffix(".tmp")
                shutil.copy2(quelle, halb)
                halb.replace(ziel)
    abgleich._sicher_schreiben(datei, alt)          # zuletzt: bricht es vorher ab, läuft alles noch einmal
    return alt


def kreise(home):
    """Alle Kinder mit gemeinsamem Lernstand. Leer, solange noch keins abgeglichen hat.
    Ein unlesbarer Bestand wirft ValueError — zuordnen auf gut Glück gibt es nicht."""
    home = Path(home)
    ordner = home / "stand"
    if not ordner.is_dir():
        return []
    with _gesperrt(ordner):
        bestaende = []
        for datei in sorted(ordner.glob("*.json")):
            b = abgleich.stand_lesen(datei)
            if not isinstance(b, dict) or not isinstance(b.get("geraete"), dict):
                raise ValueError("Bestand unlesbar")
            if not b.get("kid"):
                b["kid"] = secrets.token_hex(8)
                abgleich._sicher_schreiben(datei, b)
            bestaende.append(b | {"stem": b.get("ur") or datei.stem})
        if not bestaende:
            return []
        for b in _eindeutig(bestaende):
            b["namen"] = {g.get("name") for g in b["geraete"].values()} - {None} or {b["stem"]}
        alt = _altlasten(home, bestaende)
    gebunden = {g for b in bestaende for g in b["geraete"]}
    return [SP.Kreis(b["kid"], frozenset(b["geraete"]) | {d for d, k in alt.items()
                                                         if k == b["kid"] and d not in gebunden})
            for b in bestaende]


def kreis_von(home, dev):
    """Der Kreis dieses Geräts. None nur, solange es überhaupt noch kein Kind mit Lernstand gibt."""
    alle = kreise(home)
    if not alle:
        return None
    for k in alle:
        if dev in k.geraete:
            return k
    return SP.Kreis("g" + dev, frozenset([dev]))


def kreis_gewaehlt(home, dev):
    """Für die Elternseite: der Kreis des gewählten Geräts. Ohne Gerät nur, wenn es eindeutig ist."""
    if dev:
        if not SP.DEV_RE.fullmatch(dev) or dev not in SP.geraete(alle=True):
            raise ValueError("unbekanntes Gerät")
        return kreis_von(home, dev)
    alle = kreise(home)
    if len(alle) > 1:
        raise ValueError("Bitte zuerst das Kind auswählen")
    return alle[0] if alle else None


def bestand_von(home, dev):
    """Der gemeinsame Lernstand dieses Geräts, sonst None."""
    alle = _eindeutig([abgleich.stand_lesen(p) for p in sorted((Path(home) / "stand").glob("*.json"))])
    return next((b for b in alle if dev in b["geraete"]), None)
