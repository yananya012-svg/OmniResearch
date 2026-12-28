"""FastAPI HTTP layer. Launch with python -m uvicorn main:app --port 8000."""
from contextlib import asynccontextmanager
from typing import Literal
import logging
from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field, field_validator
import config
import storage
import rag
import chat
import research
from llm import ServiceError
from reports import create_pdf

logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app):
    storage.init_db()
    yield

app = FastAPI(title="OmniResearch AI", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS,
                   allow_credentials=False, allow_methods=["GET","POST","DELETE"], allow_headers=["*"])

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
            "web_configured": bool(config.TAVILY_API_KEY)}

@app.get("/api/agents")
def agents():
    return {"agents": config.AGENTS}

@app.get("/api/documents")
def documents():
    return storage.documents()

@app.post("/api/documents", status_code=201)
def upload(file: UploadFile = File(...)):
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
def delete(doc_id: str):
    if not any(d["id"] == doc_id for d in storage.documents()):
        raise HTTPException(404, "Document not found.")
    rag.delete(doc_id)
    return {"deleted": True}

@app.get("/api/chat")
def history():
    return storage.messages()

@app.delete("/api/chat")
def clear_chat():
    storage.clear_chat()
    return {"deleted": True}

@app.post("/api/chat")
def send_chat(body: ChatRequest):
    try:
        return chat.reply(body.message, body.mode)
    except ServiceError as exc:
        raise HTTPException(503, str(exc)) from exc
    except Exception as exc:
        logger.exception("Chat failed")
        raise HTTPException(503, "Chat failed. Check backend logs and dependencies.") from exc

@app.post("/api/research", status_code=202)
def start(body: ResearchRequest, background: BackgroundTasks):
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
def research_history():
    return storage.jobs()

def require_job(job_id):
    job = storage.get_job(job_id)
    if not job:
        raise HTTPException(404, "Research not found")
    return job

@app.get("/api/research/{job_id}")
def research_status(job_id: str):
    return require_job(job_id)

@app.get("/api/research/{job_id}/pdf")
def pdf(job_id: str):
    job = require_job(job_id)
    if job["status"] != "completed":
        raise HTTPException(409, "Research report is not ready.")
    data = create_pdf(job)
    return Response(content=data, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="omni-{job_id}.pdf"'})
