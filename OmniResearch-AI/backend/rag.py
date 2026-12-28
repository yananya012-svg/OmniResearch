"""PDF/TXT extraction, chunking, embeddings, persistent vector search."""
from functools import lru_cache
from pathlib import Path
from threading import RLock
from uuid import uuid4
import fitz
from config import DATA
from storage import add_document

LOCK = RLock()

@lru_cache(maxsize=1)
def collection():
    import chromadb
    # Chroma's default ONNX embedding model is all-MiniLM-L6-v2.
    # It downloads on first use; subsequent requests use the cached model.
    client = chromadb.PersistentClient(path=str(DATA / "chroma"))
    return client.get_or_create_collection(name="omni_documents")

def ingest(name, raw):
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    name = name.replace("\\", "/").split("/")[-1][:180]
    extension = Path(name).suffix.lower()
    if extension == ".pdf":
        try:
            with fitz.open(stream=raw, filetype="pdf") as pdf:
                if pdf.needs_pass:
                    raise ValueError("Password-protected PDFs are not supported.")
                if len(pdf) > 150:
                    raise ValueError("PDF must be at most 150 pages.")
                pages = [(i + 1, page.get_text()) for i, page in enumerate(pdf)]
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError("Could not read PDF. Upload a valid, text-based PDF.") from exc
    elif extension == ".txt":
        try:
            pages = [(1, raw.decode("utf-8-sig"))]
        except UnicodeDecodeError as exc:
            raise ValueError("Text files must be UTF-8.") from exc
    else:
        raise ValueError("Only PDF and TXT documents are accepted.")
    splitter = RecursiveCharacterTextSplitter(chunk_size=900, chunk_overlap=140)
    doc_id = str(uuid4())
    chunks, metadata, ids = [], [], []
    for page, text in pages:
        for part in splitter.split_text(text.strip()):
            if not part.strip():
                continue
            ids.append(f"{doc_id}-{len(ids)}")
            chunks.append(part)
            metadata.append({"document_id": doc_id, "title": name, "page": page})
            if len(chunks) > 2500:
                raise ValueError("Document has too much text. Split it into smaller files.")
    if not chunks:
        raise ValueError("No readable text found. Scanned PDFs need OCR, which this MVP does not include.")
    with LOCK:
        store = collection()
        try:
            for i in range(0, len(chunks), 128):
                store.add(ids=ids[i:i+128], documents=chunks[i:i+128], metadatas=metadata[i:i+128])
            return add_document(doc_id, name, len(pages), len(chunks))
        except Exception:
            try:
                store.delete(where={"document_id": doc_id})
            except Exception:
                pass
            raise

def retrieve(query, k=5):
    from storage import documents
    if not documents():
        return []
    with LOCK:
        store = collection()
        count = store.count()
        if count == 0:
            return []
        result = store.query(query_texts=[query], n_results=min(k, count),
                             include=["documents", "metadatas", "distances"])
    return [{"kind": "document", "title": meta["title"], "page": meta["page"],
             "url": None, "excerpt": chunk, "document_id": meta["document_id"],
             "distance": round(float(distance), 4)}
            for meta, chunk, distance in zip(result["metadatas"][0], result["documents"][0], result["distances"][0])]

def delete(doc_id):
    from storage import remove_document
    with LOCK:
        collection().delete(where={"document_id": doc_id})
        remove_document(doc_id)
