# Ananya — OmniResearch AI: Aaj ka complete setup

## 1. Download aur folder open karo
ZIP extract karo. Iske andar OmniResearch-AI folder ko VS Code me **File > Open Folder** se open karo.
Agar tumhara Day 1 wala project already hai, pehle uska backup ya Git commit kar lo. Is ZIP ko alag folder me run karo; purane project ko bina backup overwrite mat karna. Is version me Day 1 ka dark lime editorial design preserve kiya gaya hai, lekin frontend aur backend ko complete integrated version me rewrite kiya hai.

Folder:
    OmniResearch-AI/
      backend/
        main.py         FastAPI routes, validation, background tasks
        config.py       Environment variables and settings
        storage.py      Persistent SQLite data
        llm.py          Gemini REST client
        rag.py          PDF extraction, chunks, vectors, retrieval
        chat.py         General and document-based chat
        research.py     Five LangGraph nodes and evidence guard
        reports.py      ReportLab PDF
        test_smoke.py   Offline tests; mocked providers
        check_rag.py    Real local RAG test; mocked Gemini
        requirements.txt
        .env.example
      frontend/
        src/
          App.jsx       React components and state
          api.js        Central API calls
          App.css       Responsive dashboard
          index.css     Fonts, palette and global CSS
          main.jsx      React mount
        package.json
        package-lock.json
        vite.config.js
        .env.example
      sample_data/
      README.md

## 2. Software verify karo
VS Code me Terminal > New Terminal (PowerShell). Root folder se:
    py -3.11 --version
    node --version
    npm --version
    git --version

Agar Python 3.11 missing ho, python.org se install karo. Compatible Python 3.12 bhi try kar sakti ho. Node LTS install karo.
Windows me agar npm.ps1 blocked ho, npm.cmd use kar sakti ho. Virtual environment ke liye process-only execution policy fix neeche hai.

## 3. Backend start

Run one line at a time from project root:
    cd backend
    py -3.11 -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install --upgrade pip
    python -m pip install -r requirements.txt
    Copy-Item .env.example .env

Agar Activate.ps1 blocked:
    Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
    .\.venv\Scripts\Activate.ps1

Or activation ke bina:
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe -m uvicorn main:app --port 8000

Dependencies installation time machine/internet par depend karega. Agar pip error aaye, first actual error line read karo. Don't install random incompatible versions.

## 4. API keys (backend/.env ONLY)
1. Open https://aistudio.google.com/apikey . Sign in and create a Gemini API key with your authorized Google project.
2. Open https://app.tavily.com/ . Sign in, get your API key if you want web research. Check account quotas and billing.
3. In VS Code open backend/.env, fill your own values (never post secrets in chat or GitHub):

    GEMINI_API_KEY=YOUR_ACTUAL_GEMINI_KEY
    GEMINI_MODEL=
    TAVILY_API_KEY=YOUR_ACTUAL_TAVILY_KEY
    CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173

GEMINI_MODEL blank means backend model list se supported Flash text model choose karega. If model not available, choose an available compatible model from AI Studio and set exact model ID. Do not assume free quota or that every model is enabled. For document-only research, Tavily key optional hai. Gemini key is required for AI analysis, even documents-only research.
Do NOT put secrets in frontend/.env, because Vite public variables browser me visible hote hain.

Start:
    python -m uvicorn main:app --port 8000

Keep this terminal running. Visit http://localhost:8000/docs and http://localhost:8000/api/health.
Configuration flags true mean key set hai — actual provider success ko prove nahi karta.

## 5. Frontend start in second terminal
VS Code: Terminal > New Terminal. Root folder se:
    cd frontend
    npm ci
    Copy-Item .env.example .env
    npm run dev

If npm ci fails because lockfile mismatch, run npm install then npm run dev.
Open browser: http://localhost:5173. Two terminals running hone chahiye.
Frontend port 5173 and backend port 8000. Port already occupied? Stop old server or update URL and CORS together. Avoid starting the app with two backends.

## 6. End-to-end demonstration (important)
### A. Chatbot
Go to AI Chat > General. Ask: "Explain RAG in three simple bullet points." Verify a real Gemini response. Refresh page to check conversation saved.
### B. Document RAG
Go to Knowledge Base and upload sample_data/omni_demo.pdf or omni_demo.txt (fictional/synthetic facts). First upload can download MiniLM embeddings. Wait for indexed chunks.
Go to AI Chat, choose Document RAG. Ask:
- On which date did the fictional Project Atlas start?
- How many documents did it index?
- Who was the fictional project lead?
Expected evidence: 12 March 2025, 240 documents, Mira Sen, with a document/page citation. Ask "What was Atlas's total funding?" — file does not contain it; AI should say evidence insufficient, not guess. Check actual source excerpts.
### C. Multi-agent workflow
Go to New Research, select Quick and Documents only. Topic: "Summarize the fictional Project Atlas library pilot, its collection size and limitations." Click Start research. Observe actual Agent Activity. Web Research is skipped by design. The remaining nodes process the request, retrieve data, assess quotes and write the report.
Then try Deep + Web + documents with a real research topic and Tavily key e.g. "How does RAG improve question answering?" Verify at least some real URL sources appear. No claim of verification without reviewing evidence.
### D. Reports and persistence
Click Reports, open completed job, review evidence ledger, click PDF download. Refresh page; history stays saved by SQLite.
Delete an uploaded test file and verify it no longer appears in the knowledge base. Past saved research/chat may retain excerpts.

## 7. Test the project
In backend terminal after stopping uvicorn, active venv:
    python -m unittest -v test_smoke
    python check_rag.py
The second test downloads the embedding model if not cached, indexes the sample PDF, retrieves evidence, runs the real LangGraph with mocked Gemini, and generates a PDF.
In frontend:
    npm run build
These are automated tests and a compile check. Manual steps above verify actual external services and RAG. Smoke tests use mocked external services. Use measured results, not invented accuracy numbers.

## 8. Actual workflow in simple Hinglish
Frontend (React): user topic type karti hai, useState stores value. fetch API backend ko HTTP request bhejta hai.
Backend (FastAPI): Pydantic checks input. SQLite stores queued job; BackgroundTasks runs research without waiting for browser. Frontend periodically GET request bhejkar agent status dekhta hai.
Chatbot: general mode model ko conversation context deta hai. Documents mode pehle vector retrieval karta hai, fir relevant text Gemini ko deta hai.
RAG: PDF text extract -> 900-character overlapping chunks -> embedding vectors -> Chroma persistent collection -> similar question vectors se relevant passages -> model ko evidence with IDs.
Agents:
1. Planner (LLM): research topic ko search queries me convert karta hai.
2. Web Research (tool): Tavily API se sources/excerpts laata hai; duplicates URL se remove karta hai.
3. Document (tool): Chroma se relevant chunks retrieve karta hai, page metadata ke saath.
4. Verification (LLM plus code): source-based claims, uncertainty and exact quotes propose karta hai. Python source IDs and quotes validate karta hai. This is not independent truth verification.
5. Writer (LLM): evidence-supported claims se summary and limitations synthesize karta hai. ReportLab stored report ko PDF me convert karta hai.
LangGraph: nodes and edges define flow; shared TypedDict state intermediate data carry karta hai. Quick makes one query; Deep makes up to three. Web/Documents modes decide tool usage. This is a bounded agent workflow, not independent AI workers with unlimited autonomy.

## 9. Copilot prompt to paste
Open VS Code GitHub Copilot Chat in Agent mode. Paste:

You are my beginner-friendly AI engineering mentor. Inspect the complete existing OmniResearch AI repository. Do not overwrite my .env or expose API keys. Explain each file and important function in simple Hinglish. Keep my Instrument Serif/Space Grotesk/IBM Plex Mono design, obsidian/forest/lime CSS and responsive dashboard. Check Python 3.11 and Node prerequisites, install backend/requirements.txt in a virtual environment, install frontend dependencies using npm ci, and run backend smoke tests and npm run build. Fix real errors only, with minimal changes. Do not replace actual Gemini REST, Chroma semantic vector retrieval, LangChain text splitters, LangGraph state orchestration, SQLite history, evidence quote validation or ReportLab PDF export with mock UI or static results. Run the local FastAPI and React servers; ask me to enter my own API keys into backend/.env privately. Never print keys. Guide me through the synthetic Atlas PDF test, a general chat, document-grounded chat, documents-only multi-agent research, optional Tavily web research, live status, sources, PDF download and persistence. Tell me honestly what passed, what was only mocked, and what was not tested. Explain any changed code line by line and quiz me on the data flow. Do not add authentication or deploy publicly without a separate security review.

## 10. GitHub
Only after manual tests pass, in root:
    git init
    git add .
    git status
Check that .env, data, .venv, node_modules are not staged! .env.example is safe.
    git commit -m "Build evidence-first OmniResearch AI MVP"
Create a new empty GitHub repository and follow its shown push commands. Do not commit API keys. Use screenshots and a short demo video in your portfolio after verifying results.

## 11. 10 interview answers
1. Project kya karta hai? User research query enter karti hai, agents web/doc evidence laate hain, claim assessment karte hain and report create karte hain. Chatbot follow-up answers de sakta hai.
2. RAG vs normal chatbot? Normal model existing model knowledge use karta hai; RAG pehle external evidence retrieve karke context deta hai.
3. Embedding? Text ka numerical vector jo semantic relationships represent karta hai.
4. ChromaDB? Persistent vector store jisme chunks, vectors aur source metadata store hote hain.
5. Chunking kyun? Full document model ko dene ke bajaye relevant portions retrieve karne ke liye; overlap boundaries par context preserve karta hai.
6. LangGraph? Graph nodes/edges aur shared state se agent workflow orchestrate karta hai.
7. Agents vs RAG? RAG retrieves relevant information; agent workflow plans, uses tools, assesses and synthesizes.
8. Hallucination kaise reduce? Retrieval grounding, source IDs, source excerpts and exact-quote validation. Guarantees nahi.
9. FastAPI async background? POST request job ID return karta hai; backend BackgroundTasks me graph execute karta hai; frontend polls status. Restart se job lost ho sakti hai; production needs durable queue.
10. Data persistence? SQLite stores metadata, chats, jobs and reports; Chroma stores document vectors/chunks across restarts.

## Resume — only after implemented and tested on your machine
OmniResearch AI | React, Python, FastAPI, Gemini, LangChain, ChromaDB, LangGraph, SQLite
- Built a research workspace with conversational AI, document-grounded RAG, and a five-stage LangGraph research workflow.
- Implemented semantic PDF/TXT retrieval with source/page metadata and claim-evidence quote validation.
- Designed asynchronous research-job status polling, persistent history, and downloadable evidence reports.

Do not call it independently verified, production-ready, or claim accuracy without an evaluation.
