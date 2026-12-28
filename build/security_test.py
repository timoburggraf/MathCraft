"""Synthetic authorization and replay checks; no live data, devices or paid models."""
import hashlib
import hmac
import json
from pathlib import Path
import re
import sys
import secrets
import tempfile
import unittest
import shutil
import subprocess
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tutor"))
import server
import eltern
import lehrer
import speicher
from security import COOKIE


class AccessTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="mathcraft-security-test-")
        self.addCleanup(self.tmp.cleanup)
        self.now = 2000000000
        self.password = secrets.token_urlsafe(24)  # pro Lauf neu, nie ein fester Wert
        self.app = server.build_app({"TESTING": True, "MC_STATE_HOME": self.tmp.name,
                     "MATHCRAFT_PARENT_PASSWORD": self.password,
                     "MATHCRAFT_SESSION_KEY": "synthetic-session-signing-key-only-tests",
                     "MATHCRAFT_DEVICE_KEY": "synthetic-device-root-key-only-tests",
                     "MC_TEST_CLOCK": lambda: self.now})
        self.client = self.app.test_client()
        self.access = self.app.extensions["mathcraft_security"]
        self.dev = "1234567890abcdef"
        self.base = "https://localhost"

    def get(self, path, **kwargs):
        return self.client.get(path, base_url=self.base, **kwargs)

    def post(self, path, **kwargs):
        return self.client.post(path, base_url=self.base, **kwargs)

    def login(self):
        form = self.get("/login")
        token = re.search(r'name="csrf" value="([^"]+)"', form.text).group(1)
        return self.post("/login", data={"csrf": token, "password": self.password},
                         headers={"Origin": self.base})

    def csrf(self):
        with self.access.connect() as db:
            return db.execute("SELECT csrf FROM sessions ORDER BY expires DESC LIMIT 1").fetchone()[0]

    def pair(self, paid=False):
        code = self.access.pair_code(self.dev, paid)
        result = self.post("/pair", json={"dev": self.dev, "code": code}, headers={"Origin": "https://localhost"})
        self.assertEqual(result.status_code, 200)
        return result.json["key"]

    def signed(self, key, path, payload, nonce="a"*32, stamp=None, dev=None):
        raw = json.dumps(payload, separators=(",", ":")).encode()
        stamp = str(self.now if stamp is None else stamp)
        canonical = "\n".join(("POST", path, stamp, nonce, hashlib.sha256(raw).hexdigest()))
        signature = hmac.new(key.encode(), canonical.encode(), hashlib.sha256).hexdigest()
        headers = {"X-MC-Device": dev or self.dev, "X-MC-Time": stamp,
                   "X-MC-Nonce": nonce, "X-MC-Signature": signature, "Content-Type": "application/json"}
        return raw, headers

    def test_provider_exception_content_is_not_sent_to_device(self):
        import erklaerer
        from types import SimpleNamespace
        def fail(**kwargs):
            raise RuntimeError("synthetic-sensitive-provider-detail-for-test")
        client = SimpleNamespace(messages=SimpleNamespace(stream=fail))
        with patch("erklaerer.aufgabe", return_value=({"skill": "synthetic", "stage": 1}, {"type": "zahl", "q": "fixture"})):
            result = list(erklaerer.erklaere_stream("synthetic-unit", 0, client=client, ohne_cache=True))
        self.assertEqual(result, [("weg", "Aufruf gescheitert: RuntimeError")])

    def test_anonymous_parent_and_paid_routes_fail_closed(self):
        for path in ["/eltern", "/zaehlstand"]:
            self.assertEqual(self.get(path).status_code, 401)
        for path in ["/tutor", "/tutor-jetzt", "/wunsch", "/geraet", "/elternbogen", "/sync", "/erklaer", "/stand"]:
            self.assertEqual(self.post(path, json={}).status_code, 401)

    def test_all_private_http_including_login_refused(self):
        for path in ["/eltern", "/login", "/sync", "/pair"]:
            self.assertEqual(self.client.get(path, base_url="http://localhost").status_code, 426)
        self.assertEqual(self.client.get("/health", base_url="http://localhost").status_code, 200)

    def test_login_secure_cookie_legitimate_view_and_logout(self):
        result = self.login()
        self.assertEqual(result.status_code, 303)
        cookie = result.headers["Set-Cookie"]
        for flag in ["Secure", "HttpOnly", "SameSite=Strict", "Path=/"]:
            self.assertIn(flag, cookie)
        with patch.object(eltern, "seite", return_value='<html><form method="post" action="/geraet"></form></html>'):
            page = self.get("/eltern")
        self.assertEqual(page.status_code, 200)
        self.assertIn('name="csrf"', page.text)
        self.assertIn("/device/pair-code", page.text)
        self.assertEqual(self.post("/logout", data={"csrf": self.csrf()}).status_code, 303)
        self.assertEqual(self.get("/eltern").status_code, 401)

    def test_parent_post_requires_one_time_csrf_and_same_origin(self):
        self.login(); token = self.csrf()
        self.assertEqual(self.post("/geraet", data={"dev": self.dev, "art": "aus"}).status_code, 403)
        self.assertEqual(self.post("/geraet", data={"dev": self.dev, "art": "aus", "csrf": token},
                                   headers={"Origin": "https://attacker.invalid"}).status_code, 403)
        with patch.object(speicher, "ignoriert_setzen") as changed:
            result = self.post("/geraet", data={"dev": self.dev, "art": "aus", "csrf": token})
            self.assertEqual(result.status_code, 303); changed.assert_called_once()
            self.assertEqual(self.post("/geraet", data={"dev": self.dev, "art": "aus", "csrf": token}).status_code, 403)

    def test_elternbogen_needs_login_and_one_time_csrf(self):
        bogen = {"dev": self.dev, **{k: "3" for k in speicher.BOGEN_SCHLUESSEL}}
        # ohne Anmeldung: 401, und es wird nichts gespeichert
        with patch.object(speicher, "elternbogen_speichern") as saved:
            self.assertEqual(self.post("/elternbogen", data=bogen).status_code, 401)
            saved.assert_not_called()
        self.login(); token = self.csrf()
        # angemeldet, aber ohne CSRF-Token oder von fremder Herkunft: 403
        with patch.object(speicher, "elternbogen_speichern") as saved:
            self.assertEqual(self.post("/elternbogen", data=bogen).status_code, 403)
            self.assertEqual(self.post("/elternbogen", data=dict(bogen, csrf=token),
                                       headers={"Origin": "https://attacker.invalid"}).status_code, 403)
            saved.assert_not_called()
        # mit Token: angenommen und zurück auf die Elternseite; ein zweites Mal mit demselben Token nicht
        token = self.csrf()
        with patch.object(speicher, "elternbogen_speichern") as saved:
            result = self.post("/elternbogen", data=dict(bogen, csrf=token))
            self.assertEqual(result.status_code, 303)
            self.assertEqual(result.headers["Location"], "/eltern?spieler=1234567890abcdef#elternbogen")
            saved.assert_called_once()
            self.assertEqual(self.post("/elternbogen", data=dict(bogen, csrf=token)).status_code, 403)
        # Ungültiges wird nach bestandener Prüfung des Tokens mit 400 abgewiesen, nie gespeichert
        with patch.object(speicher, "elternbogen_speichern") as saved:
            self.assertEqual(self.post("/elternbogen", data=dict(bogen, knobeln="5", csrf=self.csrf())).status_code, 400)
            self.assertEqual(self.post("/elternbogen", data=dict(bogen, extra="1", csrf=self.csrf())).status_code, 400)
            saved.assert_not_called()

    def test_login_form_replay_and_login_csrf_refused(self):
        form = self.get("/login"); token = re.search(r'name="csrf" value="([^"]+)"', form.text).group(1)
        self.assertEqual(self.post("/login", data={"csrf": token, "password": self.password},
                                   headers={"Origin": "https://attacker.invalid"}).status_code, 403)
        self.assertEqual(self.post("/login", data={"csrf": token, "password": self.password}).status_code, 303)
        self.assertEqual(self.post("/login", data={"csrf": token, "password": self.password}).status_code, 403)

    def test_wrong_password_and_guessing_limit(self):
        for index in range(6):
            form = self.get("/login"); token = re.search(r'name="csrf" value="([^"]+)"', form.text).group(1)
            result = self.post("/login", data={"csrf": token, "password": "wrong-synthetic"})
            self.assertEqual(result.status_code, 401 if index < 5 else 429)

    def test_pair_code_one_use_expiration_and_device_binding(self):
        code = self.access.pair_code(self.dev)
        self.assertEqual(self.post("/pair", json={"dev": "abcdef0123456789", "code": code}).status_code, 401)
        self.assertEqual(self.post("/pair", json={"dev": self.dev, "code": code}).status_code, 200)
        self.assertEqual(self.post("/pair", json={"dev": self.dev, "code": code}).status_code, 401)
        code = self.access.pair_code(self.dev); self.now += 301
        self.assertEqual(self.post("/pair", json={"dev": self.dev, "code": code}).status_code, 401)

    def test_signed_sync_own_device_only_and_no_paid_generation_without_new_events(self):
        key = self.pair()
        raw, headers = self.signed(key, "/sync", {"dev": self.dev, "ev": []})
        with patch.object(speicher, "schreibe", return_value=(0, 0)), patch.object(speicher, "wuensche_lesen", return_value=[]), patch.object(lehrer, "lies_plan", return_value=None), \
             patch.object(lehrer, "vielleicht_nachdenken") as paid:
            self.assertEqual(self.post("/sync", data=raw, headers=headers).status_code, 200)
            paid.assert_not_called()
        raw, headers = self.signed(key, "/sync", {"dev": "abcdef0123456789", "ev": []}, nonce="b"*32)
        with patch.object(speicher, "schreibe") as changed:
            self.assertEqual(self.post("/sync", data=raw, headers=headers).status_code, 403);changed.assert_not_called()

    def test_sync_with_new_events_asks_tutor_and_returns_check_request(self):
        # Elternwunsch 23.11.2026: Nach einer Übertragung mit Neuem plant der Tutor
        # selbst; ob er wirklich läuft, entscheiden faellig() und der Tagesdeckel
        # in lehrer.vielleicht_nachdenken (tutor_denkcheck_test.py).
        key = self.pair()
        raw, headers = self.signed(key, "/sync", {"dev": self.dev, "ev": []})
        plan = {"plan": [], "denkcheck": {"anfordern": True, "t": 123, "bereiche": ["umkehren"], "grund": "g"}}
        with patch.object(speicher, "schreibe", return_value=(3, 3)), patch.object(speicher, "wuensche_lesen", return_value=[]), \
             patch.object(lehrer, "lies_plan", return_value=plan), patch.object(lehrer, "vielleicht_nachdenken") as tutor:
            r = self.post("/sync", data=raw, headers=headers)
            self.assertEqual(r.status_code, 200)
            tutor.assert_called_once()
            self.assertEqual(r.get_json()["denkcheck"], {"t": 123, "bereiche": ["umkehren"]})
        raw, headers = self.signed(key, "/sync", {"dev": self.dev, "ev": []}, nonce="c"*32)
        plan["denkcheck"] = {"anfordern": False, "bereiche": [], "grund": "g"}
        with patch.object(speicher, "schreibe", return_value=(3, 0)), patch.object(speicher, "wuensche_lesen", return_value=[]), \
             patch.object(lehrer, "lies_plan", return_value=plan), patch.object(lehrer, "vielleicht_nachdenken") as tutor:
            r = self.post("/sync", data=raw, headers=headers)
            tutor.assert_not_called()
            self.assertIsNone(r.get_json()["denkcheck"])
        # Es folgen weitere Häppchen: der Tutor wartet auf das letzte.
        raw, headers = self.signed(key, "/sync", {"dev": self.dev, "ev": [], "mehr": True}, nonce="d"*32)
        with patch.object(speicher, "schreibe", return_value=(3, 3)), patch.object(speicher, "wuensche_lesen", return_value=[]), \
             patch.object(lehrer, "lies_plan", return_value=plan), patch.object(lehrer, "vielleicht_nachdenken") as tutor:
            self.assertEqual(self.post("/sync", data=raw, headers=headers).status_code, 200)
            tutor.assert_not_called()
        # Erledigt (nach den Ergebnissen aller Geräte): die Anforderung geht nicht mehr hinaus.
        raw, headers = self.signed(key, "/sync", {"dev": self.dev, "ev": []}, nonce="e"*32)
        plan["denkcheck"] = {"anfordern": True, "t": 123, "bereiche": ["umkehren"], "grund": "g", "stand": {"umkehren": 0}}
        with patch.object(speicher, "schreibe", return_value=(3, 0)), patch.object(speicher, "wuensche_lesen", return_value=[]), \
             patch.object(speicher, "alle_ereignisse", return_value=[{"e": "c", "k": "umkehren", "t": 1}]), \
             patch.object(lehrer, "lies_plan", return_value=plan):
            self.assertIsNone(self.post("/sync", data=raw, headers=headers).get_json()["denkcheck"])
        # Ein beschädigter Plan lässt die Übertragung nicht scheitern.
        raw, headers = self.signed(key, "/sync", {"dev": self.dev, "ev": []}, nonce="f"*32)
        with patch.object(speicher, "schreibe", return_value=(3, 0)), patch.object(speicher, "wuensche_lesen", return_value=[]), \
             patch.object(lehrer, "lies_plan", return_value={"denkcheck": {"anfordern": True, "t": 5, "bereiche": 5}}):
            r = self.post("/sync", data=raw, headers=headers)
            self.assertEqual(r.status_code, 200); self.assertIsNone(r.get_json()["denkcheck"])

    def test_stand_unsigned_refused_foreign_dev_403_and_own_stand_only(self):
        # Gemeinsamer Lernstand (1.27): wie /sync nur mit Gerätesignatur und nur der eigene Stand.
        meldung = {"v": 1, "dev": self.dev, "name": "Synthetisch", "erst": True, "stand": {}}
        self.assertEqual(self.post("/stand", json=meldung).status_code, 401)
        self.assertEqual(self.client.post("/stand", json=meldung, base_url="http://localhost").status_code, 426)
        key = self.pair()
        raw, headers = self.signed(key, "/stand", dict(meldung, dev="abcdef0123456789"))
        self.assertEqual(self.post("/stand", data=raw, headers=headers).status_code, 403)
        self.assertFalse((self.access.home / "stand").exists())
        raw, headers = self.signed(key, "/sync", meldung, nonce="b"*32)       # Signatur gilt nur für ihren Pfad
        self.assertEqual(self.post("/stand", data=raw, headers=headers).status_code, 401)
        raw, headers = self.signed(key, "/stand", dict(meldung, name=""), nonce="c"*32)
        r = self.post("/stand", data=raw, headers=headers)
        self.assertEqual((r.status_code, r.get_json()), (409, {"error": "Spielername fehlt"}))
        raw, headers = self.signed(key, "/stand", [1], nonce="d"*32)
        self.assertEqual(self.post("/stand", data=raw, headers=headers).status_code, 400)
        raw, headers = self.signed(key, "/stand", dict(meldung, avatar={"name": "Geheim"}), nonce="e"*32)
        r = self.post("/stand", data=raw, headers=headers)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.get_json()["ok"])
        self.assertNotIn("avatar", r.get_json())
        self.assertNotIn("Geheim", r.text)
        with patch.object(speicher, "ignorierte", return_value={self.dev}):
            raw, headers = self.signed(key, "/stand", meldung, nonce="f"*32)
            r = self.post("/stand", data=raw, headers=headers)
            self.assertEqual((r.status_code, r.get_json()), (409, {"error": "nicht mitgezählt"}))

    def test_emulators_report_nothing(self):
        key = self.pair()
        meldung = {"v": 1, "dev": self.dev, "name": "Alex", "erst": True, "stand": {}}
        for index, ua in enumerate(("Mozilla/5.0 (Linux; Android 14; sdk_gphone64_x86_64; wv)",
                                    "Dalvik/2.1.0 (Linux; Android 9; Android SDK built for x86; sdk_phone)",
                                    "Android Emulator", "Mozilla/5.0 (Linux; Android 13; emu64x)")):
            for path in ("/stand", "/sync"):
                raw, headers = self.signed(key, path, meldung, nonce=f"{index}{path == '/sync':d}" + "0" * 30)
                with patch.object(speicher, "schreibe") as changed:
                    r = self.post(path, data=raw, headers=dict(headers, **{"User-Agent": ua}))
                    self.assertEqual(r.status_code, 403, (path, ua))
                    changed.assert_not_called()
        self.assertFalse((self.access.home / "stand").exists())
        raw, headers = self.signed(key, "/stand", meldung)
        ua = "Mozilla/5.0 (Linux; Android 14; Tablet; wv) AppleWebKit/537.36"
        self.assertEqual(self.post("/stand", data=raw, headers=dict(headers, **{"User-Agent": ua})).status_code, 200)

    def test_signature_body_path_and_timestamp_binding(self):
        key = self.pair();raw, headers = self.signed(key, "/sync", {"dev": self.dev, "ev": []})
        self.assertEqual(self.post("/sync", data=raw+b" ", headers=headers).status_code, 401)
        self.assertEqual(self.post("/erklaer", data=raw, headers=headers).status_code, 401)
        raw, headers = self.signed(key, "/sync", {}, stamp=self.now-301)
        self.assertEqual(self.post("/sync", data=raw, headers=headers).status_code, 401)

    def test_device_replay_rejected_across_new_app_instance(self):
        key=self.pair();raw,headers=self.signed(key,"/sync",{"dev":"abcdef0123456789","ev":[]})
        self.assertEqual(self.post("/sync",data=raw,headers=headers).status_code,403)
        self.assertEqual(self.post("/sync",data=raw,headers=headers).status_code,409)
        other=server.build_app(dict(self.app.config));client=other.test_client()
        self.assertEqual(client.post("/sync",data=raw,headers=headers,base_url=self.base).status_code,409)

    def test_revocation_immediate_and_paid_permission_separate(self):
        key=self.pair();raw,headers=self.signed(key,"/erklaer",{"u":"synthetic-unit","i":0})
        with patch("erklaerer.erklaere_stream") as paid:
            self.assertEqual(self.post("/erklaer",data=raw,headers=headers).status_code,403);paid.assert_not_called()
        self.login();self.assertEqual(self.post("/device/revoke",data={"csrf":self.csrf(),"dev":self.dev}).status_code,303)
        raw,headers=self.signed(key,"/sync",{"dev":self.dev,"ev":[]},nonce="b"*32)
        self.assertEqual(self.post("/sync",data=raw,headers=headers).status_code,401)

    def test_paid_explanation_daily_limit_with_fake_model(self):
        key=self.pair(paid=True)
        for index in range(11):
            self.now += 61
            raw,headers=self.signed(key,"/erklaer",{"u":"synthetic-unit","i":0},nonce=f"{index:032x}")
            with patch("erklaerer.erklaere_stream",return_value=iter([("txt","synthetic explanation")])):
                result=self.post("/erklaer",data=raw,headers=headers,buffered=True)
                self.assertEqual(result.status_code,200 if index<10 else 429)

    def test_cors_restricted_and_parent_response_never_shared(self):
        self.assertNotIn("Access-Control-Allow-Origin",self.get("/eltern",headers={"Origin":"https://attacker.invalid"}).headers)
        self.assertEqual(self.post("/pair",json={},headers={"Origin":"https://attacker.invalid"}).status_code,403)
        result=self.client.options("/sync",base_url=self.base,headers={"Origin":"https://localhost"})
        self.assertEqual(result.status_code,204)
        self.assertEqual(result.headers["Access-Control-Allow-Origin"],"https://localhost")
        self.assertNotIn("Access-Control-Allow-Credentials",result.headers)

    def test_host_rebinding_payload_size_and_session_expiry(self):
        self.assertEqual(self.get("/health",headers={"Host":"attacker.invalid"}).status_code,400)
        self.assertEqual(self.post("/pair",data=b"x"*(server.MAX_BODY+1),content_type="application/json").status_code,413)
        self.login();self.now+=8*3600+1;self.assertEqual(self.get("/eltern").status_code,401)

    @unittest.skipUnless(shutil.which("node"), "Node required for actual frontend/server protocol compatibility")
    def test_actual_frontend_signature_matches_server_and_never_follows_new_host(self):
        key = self.pair()
        source = (ROOT / "src/app.html").read_text()
        block = source[source.index("const serverUrl ="):source.index("/* ===== End secure device connection.")]
        bootstrap = """const input=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const crypto=require('node:crypto').webcrypto;
const S={dev:input.dev,server:'https://localhost'}; const NATIVE=false, CAP={};
const localStorage={getItem:()=>JSON.stringify({...input,server:'https://localhost',expires:input.now+3600})};
const now=input.now; const RealDate=Date; global.Date=class extends RealDate{static now(){return now*1000;}};
let captured; const fetch=async(url,options)=>{captured={url,...options};return {ok:true};};
"""
        tail = """(async()=>{await privateRequest('/sync',{dev:S.dev,ev:[]});const first=captured;
S.server='https://attacker.invalid';let refused=false;try{await privateRequest('/sync',{});}catch(e){refused=true;}
process.stdout.write(JSON.stringify({first,refused}));})().catch(()=>process.exit(1));"""
        process = subprocess.run(["node", "-e", bootstrap + block + tail],
                                 input=json.dumps({"dev":self.dev,"key":key,"now":self.now}),
                                 capture_output=True,text=True,check=True)
        result=json.loads(process.stdout)
        self.assertTrue(result["refused"])
        self.assertEqual(result["first"]["credentials"],"omit")
        with patch.object(speicher,"schreibe",return_value=(0,0)),patch.object(speicher,"wuensche_lesen",return_value=[]), \
             patch.object(lehrer,"lies_plan",return_value=None):
            response=self.post("/sync",data=result["first"]["body"],headers=result["first"]["headers"])
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.headers.get("Cache-Control"), "no-store")


if __name__ == "__main__":
    unittest.main()
