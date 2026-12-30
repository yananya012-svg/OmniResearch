"""Shared configuration. Secrets are read only by the Python backend."""
import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
DATA = Path(os.getenv("OMNI_DATA_DIR", str(ROOT / "data"))).resolve()
DATA.mkdir(parents=True, exist_ok=True)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "").strip()
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "").strip()
_configured_cors_origins = [
    x.strip()
    for x in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    if x.strip()
]
CORS_ORIGINS = list(dict.fromkeys([
    *_configured_cors_origins,
    "https://omniresearch-ai-mu.vercel.app",
    "https://omniresearch-api.onrender.com",
]))
AUTH_USERNAME = os.getenv("OMNI_AUTH_USERNAME", "").strip()
AUTH_PASSWORD = os.getenv("OMNI_AUTH_PASSWORD", "").strip()
SESSION_SECRET = os.getenv("OMNI_SESSION_SECRET", "").strip()
SESSION_DATABASE_URL = os.getenv("SESSION_DATABASE_URL", "").strip()
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").strip().lower() == "true"
MAX_UPLOAD = 10 * 1024 * 1024
AGENTS = ["Planner Agent", "Web Research Agent", "Document Agent", "Verification Agent", "Report Writer Agent"]
