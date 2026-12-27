# OmniResearch AI

A premium research and intelligence workspace built with React, Vite, custom CSS, and FastAPI.

## Project Status

Day 1 foundation completed.

## Technology Stack

- React and Vite
- Custom CSS
- Lucide React
- Python and FastAPI
- Pydantic

## Planned Features

- Gemini-powered conversational AI
- Document-based RAG
- Autonomous web research
- Multi-agent orchestration
- Evidence verification
- Research report generation

## Run locally

Backend:

```powershell
cd backend
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn main:app --reload --port 8000
```

Frontend:

```powershell
cd frontend
npm install
npm run dev -- --port 5173 --strictPort
```

Open http://localhost:5173 and the API docs at http://localhost:8000/docs.
