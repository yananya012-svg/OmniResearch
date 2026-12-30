"""FastAPI HTTP layer. Launch with python -m uvicorn main:app --port 8000."""
from contextlib import asynccontextmanager
from typing import Literal
import logging
from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field, field_validator
import config
import storage
import rag
import chat
import research
from llm import ServiceError
from reports import create_pdf
import hashlib
import hmac
import secrets
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app):
    storage.init_db()
    yield

app = FastAPI(title="OmniResearch AI", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS,
                   allow_credentials=True, allow_methods=["GET","POST","DELETE","OPTIONS"], allow_headers=["*"])

SESSION_COOKIE = "omni_session"
SESSION_TTL_SECONDS = 24 * 60 * 60
RATE_BUCKETS = defaultdict(deque)

def client_ip(request):
    forwarded = request.headers.get("x-forwarded-for")
    return forwarded.split(",", 1)[0].strip() if forwarded else (request.client.host if request.client else "unknown")

@app.middleware("http")
async def protect_usage(request: Request, call_next):
    path = request.url.path
    method = request.method.upper()
    if not path.startswith("/api/"):
        return await call_next(request)
    origin = request.headers.get("origin")
    if method in {"POST", "PUT", "PATCH", "DELETE"} and origin and origin not in config.CORS_ORIGINS:
        return JSONResponse(status_code=403, content={"detail":"Request origin is not allowed."})
    now = time.time()
    if method == "POST" and path == "/api/auth/login":
        limit, window = 5, 600
    elif method == "POST" and path == "/api/chat":
        limit, window = 10, 60
    elif method == "POST" and path == "/api/research":
        limit, window = 5, 60
    elif method == "POST" and path == "/api/documents":
        limit, window = 10, 3600
    else:
        limit, window = 60, 60
    key = (client_ip(request), method, path)
    bucket = RATE_BUCKETS[key]
    while bucket and now - bucket[0] > window:
        bucket.popleft()
    if len(bucket) >= limit:
        retry = max(1, int(window - (now - bucket[0])))
        return JSONResponse(status_code=429, content={"detail":"Rate limit reached. Please wait and retry."}, headers={"Retry-After": str(retry)})
    bucket.append(now)
    return await call_next(request)

def require_auth(request: Request):
    if config.COOKIE_SECURE and not config.SESSION_DATABASE_URL:
        raise HTTPException(status_code=503, detail="Persistent session storage is not configured.")
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise HTTPException(status_code=401, detail="Sign in required.")
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    try:
        username = storage.valid_session(token_hash)
    except storage.SessionStoreUnavailable as exc:
        logger.warning("Session database is temporarily unavailable")
        raise HTTPException(status_code=503, detail="Session service is temporarily unavailable. Please retry.") from exc
    if not username:
        raise HTTPException(status_code=401, detail="Session expired. Sign in again.")
    return username

def csrf_for_session(token: str) -> str:
    if not config.SESSION_SECRET:
        raise HTTPException(status_code=503, detail="Session security is not configured.")
    return hmac.new(
        config.SESSION_SECRET.encode(),
        b"csrf:" + token.encode(),
        hashlib.sha256,
    ).hexdigest()

def require_csrf(request: Request):
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return True
    if not config.SESSION_SECRET:
        raise HTTPException(status_code=503, detail="Session security is not configured.")
    supplied = request.headers.get("x-csrf-token", "")
    expected = csrf_for_session(token)
    if not supplied or not hmac.compare_digest(supplied, expected):
        raise HTTPException(status_code=403, detail="CSRF validation failed.")
    return True

class ChatRequest(BaseModel):
    message: str = Field(min_length=3, max_length=2000)
    mode: Literal["general", "documents"] = "general"
    @field_validator("message", mode="before")
    @classmethod
    def strip_message(cls, value):
        return value.strip() if isinstance(value, str) else value

class ResearchRequest(BaseModel):
    topic: str = Field(min_length=3, max_length=1000)
    mode: Literal["quick", "deep"] = "deep"
    source_mode: Literal["both", "web", "documents"] = "both"
    @field_validator("topic", mode="before")
    @classmethod
    def strip_topic(cls, value):
        return value.strip() if isinstance(value, str) else value

@app.get("/")
def home():
    return {"message": "OmniResearch AI", "docs": "/docs"}

@app.get("/api/health")
def health():
    return {"status": "online", "gemini_configured": bool(config.GEMINI_API_KEY),
            "web_configured": bool(config.TAVILY_API_KEY),
            "session_store_configured": bool(config.SESSION_DATABASE_URL)}

@app.get("/api/agents")
def agents(username: str = Depends(require_auth)):
    return {"agents": config.AGENTS}

@app.get("/api/documents")
def documents(username: str = Depends(require_auth)):
    return storage.documents()

@app.post("/api/documents", status_code=201)
def upload(file: UploadFile = File(...), username: str = Depends(require_auth),
           csrf_valid: bool = Depends(require_csrf)):
    name = file.filename or "unknown"
    raw = file.file.read(config.MAX_UPLOAD + 1)
    file.file.close()
    if len(raw) > config.MAX_UPLOAD:
        raise HTTPException(413, "File exceeds 10 MB.")
    if not raw:
        raise HTTPException(400, "File is empty.")
    try:
        return rag.ingest(name, raw)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        logger.exception("Document indexing failed")
        raise HTTPException(503, "Indexing failed. Check Chroma dependencies, internet and backend logs. First upload downloads an embedding model.") from exc

@app.delete("/api/documents/{doc_id}")
def delete(doc_id: str, username: str = Depends(require_auth),
           csrf_valid: bool = Depends(require_csrf)):
    if not any(d["id"] == doc_id for d in storage.documents()):
        raise HTTPException(404, "Document not found.")
    rag.delete(doc_id)
    return {"deleted": True}

@app.get("/api/chat")
def history(username: str = Depends(require_auth)):
    return storage.messages()

@app.delete("/api/chat")
def clear_chat(username: str = Depends(require_auth), csrf_valid: bool = Depends(require_csrf)):
    storage.clear_chat()
    return {"deleted": True}

@app.post("/api/chat")
def send_chat(body: ChatRequest, username: str = Depends(require_auth),
              csrf_valid: bool = Depends(require_csrf)):
    try:
        return chat.reply(body.message, body.mode)
    except ServiceError as exc:
        raise HTTPException(503, str(exc)) from exc
    except Exception as exc:
        logger.exception("Chat failed")
        raise HTTPException(503, "Chat failed. Check backend logs and dependencies.") from exc

@app.post("/api/research", status_code=202)
def start(body: ResearchRequest, background: BackgroundTasks, username: str = Depends(require_auth),
          csrf_valid: bool = Depends(require_csrf)):
    if not config.GEMINI_API_KEY:
        raise HTTPException(503, "Set GEMINI_API_KEY in backend/.env and restart.")
    if body.source_mode != "documents" and not config.TAVILY_API_KEY:
        raise HTTPException(503, "Set TAVILY_API_KEY or choose Documents only.")
    if body.source_mode == "documents" and not storage.documents():
        raise HTTPException(400, "Upload at least one document first.")
    job = storage.new_job(body.topic, body.mode, body.source_mode)
    background.add_task(research.run_job, job["id"], body.topic, body.mode, body.source_mode)
    return job

@app.get("/api/research")
def research_history(username: str = Depends(require_auth)):
    return storage.jobs()

def require_job(job_id):
    job = storage.get_job(job_id)
    if not job:
        raise HTTPException(404, "Research not found")
    return job

@app.get("/api/research/{job_id}")
def research_status(job_id: str, username: str = Depends(require_auth)):
    return require_job(job_id)

@app.get("/api/research/{job_id}/pdf")
def pdf(job_id: str, username: str = Depends(require_auth)):
    job = require_job(job_id)
    if job["status"] != "completed":
        raise HTTPException(409, "Research report is not ready.")
    data = create_pdf(job)
    return Response(content=data, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="omni-{job_id}.pdf"'})

class AuthRequest(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=200)

@app.post("/api/auth/login")
def login(body: AuthRequest, response: Response):
    if not config.AUTH_USERNAME or not config.AUTH_PASSWORD:
        raise HTTPException(503, "Server authentication is not configured.")
    if not config.SESSION_SECRET:
        raise HTTPException(503, "Session security is not configured.")
    if config.COOKIE_SECURE and not config.SESSION_DATABASE_URL:
        raise HTTPException(status_code=503, detail="Persistent session storage is not configured.")
    username_ok = hmac.compare_digest(body.username.strip(), config.AUTH_USERNAME)
    password_ok = hmac.compare_digest(body.password, config.AUTH_PASSWORD)
    if not (username_ok and password_ok):
        raise HTTPException(401, "Invalid username or password.")
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    expires = datetime.now(timezone.utc) + timedelta(seconds=SESSION_TTL_SECONDS)
    try:
        storage.create_session(token_hash, config.AUTH_USERNAME, expires.isoformat())
    except storage.SessionStoreUnavailable as exc:
        logger.warning("Session database is temporarily unavailable")
        raise HTTPException(status_code=503, detail="Session service is temporarily unavailable. Please retry.") from exc
    response.set_cookie(SESSION_COOKIE, token, httponly=True, secure=config.COOKIE_SECURE,
                        samesite="lax",
                        max_age=SESSION_TTL_SECONDS, expires=SESSION_TTL_SECONDS, path="/")
    return {"authenticated": True, "username": config.AUTH_USERNAME,
            "csrf_token": csrf_for_session(token)}

@app.get("/api/auth/me")
def auth_me(request: Request, username: str = Depends(require_auth)):
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise HTTPException(status_code=401, detail="Sign in required.")
    return {"authenticated": True, "username": username, "csrf_token": csrf_for_session(token)}

@app.post("/api/auth/logout")
def logout(request: Request, response: Response, csrf_valid: bool = Depends(require_csrf)):
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        try:
            storage.revoke_session(hashlib.sha256(token.encode()).hexdigest())
        except storage.SessionStoreUnavailable as exc:
            logger.warning("Session database is temporarily unavailable")
            raise HTTPException(status_code=503, detail="Session service is temporarily unavailable. Please retry.") from exc
    response.delete_cookie(SESSION_COOKIE, path="/", samesite="lax")
    return {"authenticated": False}
