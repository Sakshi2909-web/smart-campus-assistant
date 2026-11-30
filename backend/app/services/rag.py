"""PDF processing + RAG retrieval (Sentence Transformers + FAISS, keyword fallback)."""
import re, logging
from pypdf import PdfReader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sqlalchemy.orm import Session
from ..config import settings
from .. import models

log = logging.getLogger("rag")
_splitter = RecursiveCharacterTextSplitter(chunk_size=900, chunk_overlap=120)
_state = {"model": None, "model_failed": False, "index": None, "chunks": [], "dirty": True}

def extract_pdf(path: str) -> list[tuple[int, str]]:
    reader = PdfReader(path)
    return [(i + 1, (p.extract_text() or "").strip()) for i, p in enumerate(reader.pages)]

def split_pages(pages) -> list[tuple[int, str]]:
    out = []
    for no, text in pages:
        for piece in _splitter.split_text(text) if text else []:
            out.append((no, piece))
    return out

def mark_dirty(): _state["dirty"] = True

def _embedder():
    if _state["model"] or _state["model_failed"]: return _state["model"]
    try:
        from sentence_transformers import SentenceTransformer
        _state["model"] = SentenceTransformer(settings.EMBED_MODEL)
    except Exception as e:  # offline / not installed -> keyword fallback
        log.warning("Embedding model unavailable (%s). Using keyword retrieval.", e)
        _state["model_failed"] = True
    return _state["model"]

def _build(db: Session):
    rows = db.query(models.DocChunk).join(models.Document).all()
    _state["chunks"] = [{"id": r.id, "text": r.text, "page": r.page,
                         "doc_id": r.document_id, "title": r.document.title} for r in rows]
    _state["index"] = None
    emb = _embedder()
    if emb and _state["chunks"]:
        import faiss, numpy as np
        vecs = emb.encode([c["text"] for c in _state["chunks"]], normalize_embeddings=True)
        idx = faiss.IndexFlatIP(vecs.shape[1])
        idx.add(np.asarray(vecs, dtype="float32"))
        _state["index"] = idx
    _state["dirty"] = False

def _tokens(s: str) -> set[str]:
    return {t for t in re.findall(r"\w+", s.lower()) if len(t) > 2}

def search(db: Session, query: str, k: int = 4, min_score: float = 0.30) -> list[dict]:
    if _state["dirty"]: _build(db)
    chunks = _state["chunks"]
    if not chunks: return []
    hits = []
    if _state["index"] is not None:
        import numpy as np
        q = _embedder().encode([query], normalize_embeddings=True)
        scores, ids = _state["index"].search(np.asarray(q, dtype="float32"), min(k, len(chunks)))
        hits = [{**chunks[i], "score": float(s)} for s, i in zip(scores[0], ids[0]) if i >= 0 and s >= min_score]
    else:
        qt = _tokens(query)
        for c in chunks:
            ov = len(qt & _tokens(c["text"]))
            if ov >= 2 or (qt and ov / len(qt) >= 0.5):
                hits.append({**c, "score": ov / max(len(qt), 1)})
        hits = sorted(hits, key=lambda h: -h["score"])[:k]
    return hits
