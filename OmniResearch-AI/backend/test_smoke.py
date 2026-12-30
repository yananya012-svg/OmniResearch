"""Run with python -m unittest -v test_smoke. No API keys or API charges."""
import os
import tempfile
import unittest
import hashlib
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from http.cookies import SimpleCookie
from unittest.mock import patch
from pathlib import Path

TMP = tempfile.TemporaryDirectory()
os.environ["OMNI_DATA_DIR"] = TMP.name
os.environ["OMNI_AUTH_USERNAME"] = "test-user"
os.environ["OMNI_AUTH_PASSWORD"] = "test-password"

from fastapi.testclient import TestClient
import storage
import research
import config
import chat
from main import app
from reports import create_pdf

class SmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client_context = TestClient(app)
        cls.client = cls.client_context.__enter__()
        cls.client.post("/api/auth/login", json={"username":"test-user","password":"test-password"})
    @classmethod
    def tearDownClass(cls):
        cls.client_context.__exit__(None, None, None)
        TMP.cleanup()

    def test_health(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "online")

    def test_production_cors_allows_credentials(self):
        response = self.client.options(
            "/api/auth/login",
            headers={
                "Origin": "https://omniresearch-ai-mu.vercel.app",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.headers["access-control-allow-origin"],
            "https://omniresearch-ai-mu.vercel.app",
        )
        self.assertEqual(response.headers["access-control-allow-credentials"], "true")

    def test_secure_login_cookie_expires_in_24_hours_and_session_survives_requests(self):
        with TestClient(app, base_url="https://testserver") as client:
            with patch.object(config, "COOKIE_SECURE", True):
                issued_before = datetime.now(timezone.utc)
                response = client.post(
                    "/api/auth/login",
                    json={"username": "test-user", "password": "test-password"},
                )
                issued_after = datetime.now(timezone.utc)
            self.assertEqual(response.status_code, 200)
            cookie = SimpleCookie()
            cookie.load(response.headers["set-cookie"])
            session_cookie = cookie["omni_session"]
            self.assertTrue(session_cookie["httponly"])
            self.assertTrue(session_cookie["secure"])
            self.assertEqual(session_cookie["samesite"].lower(), "none")
            self.assertEqual(session_cookie["max-age"], "86400")
            cookie_expiry = parsedate_to_datetime(session_cookie["expires"])
            self.assertGreater(cookie_expiry, issued_before + timedelta(hours=23, minutes=59))
            self.assertLessEqual(cookie_expiry, issued_after + timedelta(hours=24, seconds=1))

            token = response.cookies.get("omni_session")
            token_hash = hashlib.sha256(token.encode()).hexdigest()
            with storage.connection() as db:
                row = db.execute(
                    "SELECT expires_at FROM sessions WHERE token_hash=?",
                    (token_hash,),
                ).fetchone()
            server_expiry = datetime.fromisoformat(row["expires_at"])
            self.assertGreater(server_expiry, issued_before + timedelta(hours=23, minutes=59))
            self.assertLessEqual(server_expiry, issued_after + timedelta(hours=24, seconds=1))
            self.assertEqual(client.get("/api/auth/me").status_code, 200)
            self.assertEqual(client.get("/api/auth/me").status_code, 200)

    def test_validation(self):
        self.assertEqual(self.client.post("/api/chat", json={"message":"  ", "mode":"general"}).status_code, 422)
        self.assertEqual(self.client.post("/api/research", json={"topic":"AI research","mode":"invalid"}).status_code, 422)

    def test_chat_without_documents(self):
        self.client.delete("/api/chat")
        response = self.client.post("/api/chat", json={"message":"When did Atlas start?", "mode":"documents"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("No document evidence", response.json()["answer"])
        self.assertEqual(len(self.client.get("/api/chat").json()), 2)
        self.client.delete("/api/chat")

    def test_chat_validates_citations(self):
        evidence = [{"title":"Sample.txt","page":1,"kind":"document","url":None,"excerpt":"Atlas began on March 12.","document_id":"sample","distance":0.2}]
        with patch.object(chat,"retrieve",return_value=evidence), patch.object(chat,"generate_json",return_value={"answer":"Atlas began on March 12 [S1]. [S9]","source_ids":["S1","S9"]}):
            response = self.client.post("/api/chat", json={"message":"When did Atlas begin?","mode":"documents"})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json()["sources"][0]["id"],"S1")
        self.assertNotIn("[S9]",response.json()["answer"])
        self.client.delete("/api/chat")

    def test_exact_quote_guard(self):
        sources = [{"id":"S1","excerpt":"The test collection contains 240 fictional documents."}]
        claims = research.validate_claims([{"claim":"It contains 240 documents.","assessment":"supported","evidence":[{"source_id":"S1","quote":"The test collection contains 240 fictional documents."}]},{"claim":"Unsupported number","assessment":"supported","evidence":[{"source_id":"S1","quote":"There are five hundred documents."}]}],sources)
        self.assertEqual(claims[0]["assessment"],"supported")
        self.assertEqual(claims[1]["assessment"],"insufficient")

    def test_upload_validation(self):
        response = self.client.post("/api/documents",files={"file":("empty.txt",b"","text/plain")})
        self.assertEqual(response.status_code,400)

    def test_research_guard(self):
        with patch.object(config,"GEMINI_API_KEY",""):
            response = self.client.post("/api/research",json={"topic":"Test topic","mode":"quick","source_mode":"web"})
        self.assertEqual(response.status_code,503)

    def test_real_pdf_and_persistence(self):
        job = storage.new_job("Test project","quick","documents")
        storage.update_agent(job["id"],config.AGENTS[0],"completed","One query")
        result={"title":"Test report","summary":"Summary","sources":[],"claims":[],"queries":["test"],"limitations":["Synthetic data"]}
        storage.set_job(job["id"],"completed",result)
        saved = self.client.get("/api/research/"+job["id"]).json()
        self.assertEqual(saved["activity"][0]["status"],"completed")
        response=self.client.get("/api/research/"+job["id"]+"/pdf")
        self.assertEqual(response.status_code,200)
        self.assertTrue(response.content.startswith(b"%PDF"))

    def test_graph_with_mocked_external_providers(self):
        try:
            import langgraph
        except ImportError:
            self.skipTest("Install langgraph to test the actual graph.")
        job=storage.new_job("Atlas research","quick","web")
        evidence={"kind":"web","url":"https://example.com","title":"Mocked demo","page":None,"excerpt":"Atlas contains 240 fictional documents."}
        responses=[{"queries":["Atlas"]},{"claims":[{"claim":"Atlas contains 240 documents.","assessment":"supported","reason":"Excerpt supports it.","evidence":[{"source_id":"S1","quote":"Atlas contains 240 fictional documents."}]}]},{"title":"Atlas","summary":"A fictional example.","limitations":["Mocked external services."]}]
        with patch.object(research,"generate_json",side_effect=responses),patch.object(research,"web_search",return_value=[evidence]):
            research.run_job(job["id"],"Atlas research","quick","web")
        saved=storage.get_job(job["id"])
        self.assertEqual(saved["status"],"completed")
        self.assertEqual(saved["result"]["claims"][0]["assessment"],"supported")
        self.assertEqual(saved["activity"][2]["status"],"skipped")

if __name__=="__main__":
    unittest.main()
