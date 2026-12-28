"""Optional integration test: real local vector indexing, no external AI keys.
First run downloads the model (~80 MB). Uses temporary storage, not your documents.
Run: python check_rag.py
"""
import os
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch

def check():
    with TemporaryDirectory(ignore_cleanup_errors=True) as temp:
        os.environ["OMNI_DATA_DIR"] = temp
        from fastapi.testclient import TestClient
        from main import app
        import rag
        import config
        import research
        sample = Path(__file__).resolve().parent.parent / "sample_data" / "omni_demo.pdf"
        with TestClient(app) as client:
            response = client.post("/api/documents", files={"file": (sample.name, sample.read_bytes(), "application/pdf")})
            assert response.status_code == 201, response.text
            doc = response.json()
            retrieved = rag.retrieve("What date did the fictional Project Atlas start?", 3)
            assert any("12 March 2025" in x["excerpt"] for x in retrieved), retrieved
            print("Real PDF indexing and embedding retrieval: PASS")
            # Actual graph and actual document retrieval; simulated Gemini responses only.
            quote = "The pilot started on 12 March 2025."
            generated = [
                {"queries": ["When did fictional Project Atlas start?"]},
                {"claims": [{"claim":"The fictional pilot started on 12 March 2025.","assessment":"supported",
                             "evidence":[{"source_id":"S1","quote":quote}],"reason":"Excerpt states the date."}]},
                {"title":"Fictional Atlas","summary":"A simulated summary.","limitations":["Test LLM response only."]}
            ]
            with patch.object(config, "GEMINI_API_KEY", "test-only-key"), patch.object(research,"generate_json",side_effect=generated):
                request = client.post("/api/research", json={"topic":"Atlas start date","mode":"quick","source_mode":"documents"})
                assert request.status_code == 202, request.text
            job = client.get("/api/research/"+request.json()["id"]).json()
            assert job["status"] == "completed", job
            assert job["result"]["claims"][0]["assessment"] == "supported", job
            assert client.get("/api/research/"+job["id"]+"/pdf").content.startswith(b"%PDF")
            print("Real API, LangGraph, retrieval and PDF flow with mocked Gemini: PASS")
            assert client.delete("/api/documents/"+doc["id"]).status_code == 200
            assert client.get("/api/documents").json() == []
            print("Document deletion: PASS")

if __name__=="__main__":
    check()
