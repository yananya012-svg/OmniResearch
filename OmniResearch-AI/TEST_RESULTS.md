# Local verification

- React/Vite production build: PASS.
- Python smoke tests: 9/9 PASS.
- Real PyMuPDF extraction, LangChain chunking, Chroma MiniLM embedding model and vector retrieval: PASS on the supplied synthetic PDF.
- Real FastAPI upload/research/poll/PDF/delete, Chroma retrieval and LangGraph invocation with mocked Gemini responses: PASS.
- Exact-quote validation: PASS for both accepted and rejected citations.
- Discovered and fixed a Chroma/tokenizers compatibility error by pinning tokenizers 0.22.2.
- Tested on Python 3.12 and Node 24 in the build environment; main packages declare Python 3.11 compatibility, but Windows installation still needs local verification.
- Live Gemini and Tavily provider calls: NOT TESTED (no user API keys).
- Manual browser interaction, Windows-specific installation, production deployment and authentication: NOT VERIFIED.
- Tests use synthetic data and do not establish research accuracy.

Run the tests and manual demonstration in START_HERE_HINGLISH.md before listing the project as completed on your resume.
