"""
Tests für four-to-six-eyes mit einem lokalen Attrappen-Server. Es werden keine echten APIs aufgerufen
und keine echten Schlüssel benötigt.

    python3 -m unittest discover tests
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import zipfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "four-to-six-eyes" / "scripts" / "frage.py"


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, code, payload):
        body = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/v1/models"):
            return self._send(200, {"data": [{"id": "gpt-6.1-sol"}, {"id": "gpt-5.5"}]})
        if self.path.startswith("/v1beta/models"):
            return self._send(200, {"models": [{"name": "models/gemini-3.8-flash"}, {"name": "models/gemini-3.6-flash"}]})
        self._send(404, {"error": {"message": "unbekannt"}})

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/v1/responses":
            model = data["model"]
            if model == "kaputt":
                return self._send(404, {"error": {"message": "The model kaputt does not exist"}})
            if model == "proxy":
                self.send_response(403)
                self.end_headers()
                self.wfile.write(b"Blocked by egress proxy")
                return
            return self._send(200, {"model": model, "status": "completed",
                                    "output": [{"type": "message", "content": [{"type": "output_text", "text": f"GPT-Text von {model}"}]}],
                                    "usage": {"input_tokens": 100, "output_tokens": 200}})
        if self.path.startswith("/v1beta/models/"):
            model = self.path.split("/")[-1].split(":")[0]
            grounding = "tools" in data
            cand = {"content": {"parts": [{"text": f"Gemini-Text von {model}"}]}, "finishReason": "STOP"}
            if grounding:
                cand["groundingMetadata"] = {"groundingChunks": [{"web": {"uri": "https://www.ris.bka.gv.at", "title": "RIS"}}]}
            return self._send(200, {"modelVersion": model, "candidates": [cand],
                                    "usageMetadata": {"promptTokenCount": 100, "candidatesTokenCount": 150, "thoughtsTokenCount": 50}})
        self._send(404, {"error": {"message": "unbekannt"}})


class FrageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), Fake)
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.tmp = Path(tempfile.mkdtemp())
        cls.anfrage = cls.tmp / "anfrage.json"
        cls.anfrage.write_text(json.dumps({"frage": "Wie hoch ist der USt-Normalsteuersatz?",
                                           "antwort": "20 % nach § 10 Abs 1 UStG."}), encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        shutil.rmtree(cls.tmp)

    def env(self, gpt=True, gemini=True, base=None):
        e = {k: v for k, v in os.environ.items() if k not in ("OPENAI_API_KEY", "GEMINI_API_KEY")}
        base = base or f"http://127.0.0.1:{self.port}"
        e["OPENAI_BASE_URL"] = f"{base}/v1"
        e["GEMINI_BASE_URL"] = f"{base}/v1beta"
        e["NO_PROXY"] = e["no_proxy"] = "127.0.0.1,localhost"  # Attrappe nie über einen Proxy ansprechen
        if gpt:
            e["OPENAI_API_KEY"] = "test-gpt"
        if gemini:
            e["GEMINI_API_KEY"] = "test-gemini"
        return e

    def run_frage(self, *args, **env):
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True,
                              env=self.env(**env), timeout=60)

    def write_req(self, payload):
        p = self.tmp / "eigene.json"
        p.write_text(json.dumps(payload), encoding="utf-8")
        return str(p)

    def test_preise_ohne_schluessel(self):
        r = self.run_frage("preise", gpt=False, gemini=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("gpt-6.1-sol", r.stdout)
        self.assertIn("Schlüssel hinterlegt: NEIN", r.stdout)

    def test_verbindungstest_ok(self):
        r = self.run_frage("verbindungstest")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(r.stdout.count("OK –"), 2)

    def test_verbindungstest_nicht_erreichbar(self):
        r = self.run_frage("verbindungstest", base="http://127.0.0.1:9")
        self.assertEqual(r.returncode, 1)
        self.assertIn("NICHT ERREICHBAR", r.stdout)
        self.assertIn("api.openai.com", r.stdout)
        self.assertIn("generativelanguage.googleapis.com", r.stdout)
        self.assertIn("admin-settings/capabilities", r.stdout)

    def test_vier_augen_standard(self):
        r = self.run_frage("--eingabe", str(self.anfrage))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("4 Augen: Claude + GPT", r.stdout)
        self.assertIn("Teil 1 – Unabhängige Zweitmeinung von GPT", r.stdout)
        self.assertIn("Teil 2 – Prüfung der Antwort durch GPT", r.stdout)
        self.assertNotIn("Gemini-Text", r.stdout)

    def test_sechs_augen(self):
        r = self.run_frage("--eingabe", str(self.anfrage), "--anbieter", "beide")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("6 Augen: Claude + GPT + Gemini", r.stdout)
        self.assertEqual(r.stdout.count("# Teil "), 4)
        self.assertIn("**Gesamt: $", r.stdout)
        self.assertIn("Denk-Tokens", r.stdout)

    def test_sechs_augen_ohne_gemini_schluessel(self):
        r = self.run_frage("--eingabe", str(self.anfrage), "--anbieter", "beide", gemini=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Nur vier Augen geprüft", r.stdout)

    def test_gegencheck_beide(self):
        r = self.run_frage("gegencheck", "--eingabe", str(self.anfrage), "--anbieter", "beide")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("GPT-Antwort zur Prüfung durch Claude", r.stdout)
        self.assertIn("Gemini-Antwort zur Prüfung durch Claude", r.stdout)
        self.assertNotIn("Teil 2", r.stdout)

    def test_zwei_modelle(self):
        r = self.run_frage("zweitmeinung", "--eingabe", str(self.anfrage), "--anbieter", "gpt", "--zwei-modelle")
        self.assertIn("GPT-Text von gpt-6.1-sol", r.stdout)
        self.assertIn("GPT-Text von gpt-5.5", r.stdout)

    def test_ersatzmodell(self):
        req = self.write_req({"frage": "Testfrage lang genug", "modell_gpt": ["kaputt", "gpt-6.1-sol"]})
        r = self.run_frage("zweitmeinung", "--eingabe", req, "--anbieter", "gpt")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Ersatzmodell verwendet", r.stdout)

    def test_proxy_sperre(self):
        req = self.write_req({"frage": "Testfrage lang genug", "modell_gpt": "proxy"})
        r = self.run_frage("zweitmeinung", "--eingabe", req, "--anbieter", "gpt")
        self.assertEqual(r.returncode, 1)
        self.assertIn("api.openai.com nicht erreichen", r.stdout)

    def test_recherche_nur_gemini(self):
        r = self.run_frage("zweitmeinung", "--eingabe", str(self.anfrage), "--anbieter", "beide", "--recherche")
        self.assertIn("Quellen der Google-Suche", r.stdout)
        self.assertIn("ris.bka.gv.at", r.stdout)

    def test_ohne_schluessel(self):
        r = self.run_frage("--eingabe", str(self.anfrage), gpt=False, gemini=False)
        self.assertEqual(r.returncode, 1)
        self.assertIn("einrichten.py", r.stderr)
        self.assertIn("NIEMALS im Chat", r.stderr)

    def test_paket_bauen(self):
        work = self.tmp / "repo"
        shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns("dist", "__pycache__", ".git"))
        (work / "four-to-six-eyes" / "einstellungen.json").write_text(
            json.dumps({"gpt": {"api_key": "test"}}), encoding="utf-8")
        r = subprocess.run([sys.executable, str(work / "einrichten.py"), "--nur-paket"],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        names = zipfile.ZipFile(work / "dist" / "four-to-six-eyes.skill").namelist()
        self.assertIn("four-to-six-eyes/SKILL.md", names)
        self.assertIn("four-to-six-eyes/scripts/frage.py", names)
        self.assertIn("four-to-six-eyes/einstellungen.json", names)
        self.assertNotIn("four-to-six-eyes/einstellungen.beispiel.json", names)


if __name__ == "__main__":
    unittest.main()
