"""General chat or document-grounded chat with visible citation references."""
import json
import re
import storage
from rag import retrieve
from research import GUARD, source_ids, valid_ids, evidence_json
from llm import generate_json, ServiceError

def reply(question, mode):
    context = source_ids(retrieve(question, 6)) if mode == "documents" else []
    prior = [{"role": m["role"], "content": m["content"][:2000]} for m in storage.messages()[-8:]]
    if mode == "documents" and not context:
        answer, used = "No document evidence was retrieved. Upload a relevant PDF or TXT file first.", []
    else:
        system = GUARD + (
            " Answer ONLY using the supplied excerpts. Cite source IDs as [S1]. If not answerable, say so; do not use outside knowledge."
            if mode == "documents" else " Answer as a general AI assistant. Do not imply that you searched the web.")
        raw = generate_json(system,
           f"Conversation context (may be incomplete): {json.dumps(prior, ensure_ascii=False)}\n"
           f"Current question: {question}\nMode: {mode}\nEvidence: {evidence_json(context)}\n"
           'Return {"answer":"...", "source_ids":["S1"]}.')
        answer = str(raw.get("answer") or "").strip()[:10000]
        if not answer:
            raise ServiceError("The model returned an empty answer. Please try again.")
        ids = valid_ids(raw.get("source_ids"), context)
        used = [s for s in context if s["id"] in ids]
        if mode == "documents" and not used:
            answer = "The model could not provide a supported citation from the retrieved excerpts. Try a more specific question."
        # Strip any citation labels that do not refer to a returned evidence item.
        answer = re.sub(r"\[S\d+\]", lambda m: m.group() if m.group()[1:-1] in ids else "[uncited]", answer)
    storage.save_chat(question, answer, used)
    return {"answer": answer, "sources": used}
