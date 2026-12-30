# OmniResearch AI — Evidence-first intelligence workspace

A single-user local MVP demonstrating a Gemini chatbot, semantic document RAG, and a five-node LangGraph research pipeline with an evidence ledger and downloadable PDFs.

## Features
- React/Vite dashboard with a custom editorial dark design, responsive navigation and accessible controls.
- General chatbot or document-grounded chat, with SQLite conversation history.
- Upload PDF or UTF-8 TXT (10 MB, 150 pages maximum); extract using PyMuPDF, split using LangChain, store embeddings in persistent ChromaDB using its default all-MiniLM-L6-v2 embedding function.
- Quick or Deep research with Web, Documents, or both; planner decides search queries. Tavily returns search excerpts; the document node performs semantic retrieval.
- LangGraph executes five role-specific nodes. FastAPI records queued/running/completed/failed job and node state; React polls this state.
- Claim-level citations and exact-quote validation, including mixed or insufficient evidence. A report writer synthesizes assessed claims; ReportLab exports the result to PDF.
- Single-user SQLite and Chroma persistence. Public API routes require a server-side login session and per-IP usage limits.

## Architecture

    React (5173)
      | HTTP JSON / form-data
    FastAPI (8000)
      |---- Chat service ---- Gemini REST
      |---- PDF/TXT ---- PyMuPDF ---- LangChain splitter ---- ChromaDB
      |---- LangGraph:
             Planner -> Web Research -> Document Retrieval
                    -> Verification -> Report Writer
      |---- SQLite (job activity, report, messages, document metadata)
      |---- ReportLab PDF

LangGraph provides orchestration. The planner, verifier and writer use an LLM. The web and document nodes use deterministic tools and may be skipped based on the user's selected source mode. This is a bounded agentic workflow, not unrestricted autonomous browsing. No separate model is trained from scratch.

## Setup (Windows PowerShell)
See START_HERE_HINGLISH.md for step-by-step commands, key setup, manual tests, Copilot instructions and interview prep. Use Python 3.11 and Node.js 20.19+ or 22.12+.

At first upload, ChromaDB downloads a local embedding model; this requires internet access. The Gemini and Tavily APIs require provider access and may have usage quotas or charges. No API keys are included.

## Endpoints

| Method | Route | Purpose |
|---|---|---|
| GET | /api/health | Backend and API-key configuration flags |
| GET | /api/agents | Agent roles |
| POST | /api/documents | Upload and index a file |
| GET | /api/documents | List indexed documents |
| DELETE | /api/documents/{id} | Delete document vectors and metadata |
| POST | /api/chat | General or RAG chat |
| GET | /api/chat | Saved chat |
| DELETE | /api/chat | Clear chat |
| POST | /api/research | Queue a research job, return 202 |
| GET | /api/research | List latest jobs |
| GET | /api/research/{id} | Poll live job and report |
| GET | /api/research/{id}/pdf | Download completed report |

FastAPI Swagger documentation: http://localhost:8000/docs

## Tests

From backend:
    python -m unittest -v test_smoke
    python check_rag.py

The tests use temporary data and mocked Gemini/Tavily calls, so no API keys are required. The optional check_rag.py also performs real PDF indexing and local vector search, and requires an initial model download (~80 MB). The graph integration test requires LangGraph installed. Manual end-to-end testing with your own keys is still required. See START_HERE_HINGLISH.md.

## Limitations / responsible use
- Personal local demo only. Do NOT expose to the public internet without authentication, per-user storage boundaries, rate limits, security review and a production worker queue.
- Research web evidence consists of Tavily search excerpts, not necessarily full pages. Citations establish provenance, not truth. Exact-quote validation proves text occurs in an excerpt; the model's semantic assessment can be wrong.
- RAG retrieves top-k vector matches; vector distance is not a probability of correctness. No OCR for image-only PDFs. Retrieval and follow-up questions may miss context.
- Uploaded text is stored locally as chunks; excerpts are sent to Gemini for analysis. Research queries are sent to Tavily. Do not upload private or confidential data. Deleting a document does not delete copies of its excerpts previously saved in conversations/reports.
- ReportLab's standard PDF fonts are Latin-1/Windows-1252; unsupported Unicode characters are replaced in PDF output. The web UI supports Unicode. Downloaded web fonts require internet; fallback fonts are configured.
- API/provider pricing, availability and models can change. Set GEMINI_MODEL to an exact available text-capable model when auto discovery does not work. Missing credentials are reported; no fabricated AI results.
- The development server's in-process background jobs are not durable across restarts; SQLite still stores reports and history. A restarted in-flight job is marked failed and can be submitted again.

## Live deployment

- Frontend: https://omniresearch-ai-mu.vercel.app
- Backend/API: https://omniresearch-api.onrender.com
- API health: https://omniresearch-api.onrender.com/api/health

The public deployment uses server-side login, HTTP rate limits and protected API routes. Session cookies and server-side session records expire after 24 hours. Vercel proxies `/api/*` requests to Render so browser API calls and the HttpOnly session cookie stay same-origin, avoiding third-party-cookie restrictions. The backend still allows the exact Vercel origin with credentialed CORS for direct cross-origin use. Gemini, Tavily, login credentials and session secrets are configured only in Render environment variables and are never committed.

### Free session persistence setup

Render Free storage is ephemeral, so production sessions use a separate PostgreSQL database. The application stores only a hash of each random session token, its username and its expiry; logout deletes the matching record. CSRF tokens are HMAC-derived from `OMNI_SESSION_SECRET`, which must remain stable.

1. Create a free PostgreSQL project with [Neon](https://neon.com/pricing). Its free plan is currently listed as permanent and includes 1 GB per project; Neon compute may scale to zero while idle.
2. In Neon, copy the pooled connection string and ensure SSL is required.
3. In the Render service dashboard, add `SESSION_DATABASE_URL` and paste the connection string directly into that secret field. Never commit or share it.
4. Confirm `OMNI_SESSION_SECRET` is present in Render and leave it unchanged. The Blueprint generates it automatically for new deployments.
5. Save the environment change and deploy. The backend creates its `omni_sessions` table automatically. `/api/health` reports `session_store_configured: true` when the URL is present.

If the database is not configured, production login returns 503 rather than silently using Render's ephemeral SQLite session table. A Neon cold start can also cause a temporary 503; retry after the database wakes. Other workspace data (documents, chats, reports and Chroma vectors) remains on the existing SQLite/filesystem and is still subject to Render Free filesystem loss.

### Production hosting limitations

- Render Free Web Services spin down after inactivity and may take 50 seconds or more to start.
- The deployed filesystem is ephemeral unless a paid persistent disk is configured. SQLite documents, messages and reports are not guaranteed to survive restarts or redeployments.
- Session records are stored in the external free PostgreSQL database once `SESSION_DATABASE_URL` is configured, so Render service restarts do not invalidate them. Neon Free may scale compute to zero while idle, so the first connection can be slower.
- ChromaDB's local embedding cache and uploaded document vectors may be lost on Render restarts/deployments unless persistent storage is configured.
- FastAPI in-process background tasks are not durable across Restarts. Do not use the free hosting setup for production-grade jobs.
- Vercel serves the React build; API secrets remain in Render, not Vercel.

## Reference documentation
- Gemini model discovery and content generation: https://ai.google.dev/api/models and https://ai.google.dev/api/generate-content
- Tavily search: https://docs.tavily.com/documentation/api-reference/endpoint/search
- LangGraph: https://docs.langchain.com/oss/python/langgraph/overview
- LangChain text splitters: https://docs.langchain.com/oss/python/integrations/splitters
- ChromaDB: https://docs.trychroma.com/
