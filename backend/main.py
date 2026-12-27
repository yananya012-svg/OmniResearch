from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from uuid import uuid4

app = FastAPI(
    title="OmniResearch AI",
    description="Autonomous Multi-Agent Research Platform",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ResearchRequest(BaseModel):
    topic: str = Field(min_length=3, max_length=2000)
    mode: str = "deep"


@app.get("/")
def home():
    return {"message": "Welcome to OmniResearch AI", "version": "0.1.0"}


@app.get("/api/health")
def health_check():
    return {"status": "online", "service": "OmniResearch Backend"}


@app.get("/api/agents")
def get_agents():
    return {
        "agents": [
            {"name": "Planner Agent", "role": "Creates research strategy", "status": "planned"},
            {"name": "Research Agent", "role": "Collects web evidence", "status": "planned"},
            {"name": "Document Agent", "role": "Retrieves document knowledge", "status": "planned"},
            {"name": "Verification Agent", "role": "Checks claims and evidence", "status": "planned"},
            {"name": "Report Agent", "role": "Generates research reports", "status": "planned"},
        ]
    }


@app.post("/api/research")
def start_research(request: ResearchRequest):
    return {
        "research_id": str(uuid4()),
        "topic": request.topic,
        "mode": request.mode,
        "status": "preview",
        "message": "Research request received successfully. AI research will be integrated on Day 4.",
    }
