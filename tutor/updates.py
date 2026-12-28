"""Public compatibility service: downloads and health only, no secrets or learner storage."""
import json
import os
from pathlib import Path
from urllib.parse import urlsplit
from flask import Flask, jsonify, request, send_file

ROOT = Path(__file__).resolve().parents[1]
app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = 4096
HOSTS = set(os.environ.get("MC_ALLOWED_HOSTS", "localhost,127.0.0.1").split(","))

@app.before_request
def only_public_downloads():
    if urlsplit(request.host_url).hostname not in HOSTS:
        return jsonify(error="unbekannter Dienstname"), 400
    if request.path not in {"/", "/health", "/version", "/app.apk"} or request.method not in {"GET", "HEAD", "OPTIONS"}:
        return jsonify(error="Private MathCraft-Funktionen ausschließlich über HTTPS:8792"), 403

@app.after_request
def safety_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    origin = request.headers.get("Origin")
    if origin in {"https://localhost", "capacitor://localhost", "null"}:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Vary"] = "Origin"
    return response

@app.get("/health")
def health():
    return jsonify(ok=True, dienst="mathcraft-updates", private_port=8792)

@app.get("/")
def start():
    return "MathCraft: APK unter /app.apk; private Elternseite ausschließlich über HTTPS:8792."

def geraet_von():
    """tablet oder handy. Fassungen bis 1.27 nennen ihr Gerät nicht; dort hilft
    die Browser-Kennung: Android-Tablets lassen das Wort „Mobile“ weg."""
    if request.args.get("geraet"):
        return request.args["geraet"]
    ua = request.headers.get("User-Agent", "")
    return "tablet" if "Android" in ua and "AppleWebKit" in ua and "Mobile" not in ua else "handy"


def kanal():
    """(Begleitzettel, APK, Dateiname, Adresse): siehe geraet_von()."""
    if geraet_von() == "tablet":
        return (ROOT / "dist/version-tablet.json", ROOT / "dist/MathCraft-Tablet.apk",
                "MathCraft-Tablet.apk", "/app.apk?geraet=tablet")
    return ROOT / "dist/version.json", ROOT / "dist/MathCraft.apk", "MathCraft.apk", "/app.apk"

@app.get("/version")
def version():
    file, apk, _, adresse = kanal()
    if not file.is_file() or not apk.is_file():
        return jsonify(error="Noch keine APK bereit"), 404
    info = json.loads(file.read_text())
    info.update(size=apk.stat().st_size, apk=adresse)
    return jsonify(info)

@app.get("/app.apk")
def download():
    _, apk, name, _ = kanal()
    if not apk.is_file():
        return jsonify(error="Noch keine APK bereit"), 404
    return send_file(apk, as_attachment=True, download_name=name,
                     mimetype="application/vnd.android.package-archive")
