import os, re, uuid
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.orm import Session
from ..database import get_db
from ..security import admin_only
from ..services import rag
from .. import models

router = APIRouter(prefix="/api/documents", tags=["documents"])
UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "uploads")
MAX_BYTES = 15 * 1024 * 1024

@router.get("")
def list_docs(db: Session = Depends(get_db), _=Depends(admin_only)):
    return [{"id": d.id, "title": d.title, "filename": d.filename, "category": d.category, "pages": d.pages,
             "chunks": d.chunk_count, "uploaded_at": d.uploaded_at.isoformat()}
            for d in db.query(models.Document).order_by(models.Document.id.desc())]

@router.post("", status_code=201)
async def upload(file: UploadFile = File(...), title: str = Form(""), category: str = Form("general"),
                 create_notice: bool = Form(False), db: Session = Depends(get_db), _=Depends(admin_only)):
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(400, "Only PDF files are supported")
    data = await file.read()
    if len(data) > MAX_BYTES: raise HTTPException(413, "PDF is larger than 15 MB")
    if not data.startswith(b"%PDF"): raise HTTPException(400, "File is not a valid PDF")
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    safe = f"{uuid.uuid4().hex}_{re.sub(r'[^A-Za-z0-9._-]', '_', file.filename)}"
    path = os.path.join(UPLOAD_DIR, safe)
    with open(path, "wb") as f: f.write(data)
    try:
        pages = rag.extract_pdf(path)
    except Exception:
        os.remove(path); raise HTTPException(400, "Could not read this PDF. It may be corrupted or encrypted.")
    chunks = rag.split_pages(pages)
    if not chunks:
        os.remove(path)
        raise HTTPException(422, "No text found. Scanned/image-only PDFs are not supported yet.")
    doc = models.Document(title=title.strip() or file.filename, filename=safe, category=category,
                          pages=len(pages), chunk_count=len(chunks))
    doc.chunks = [models.DocChunk(page=p, text=t) for p, t in chunks]
    db.add(doc); db.flush()
    if create_notice:
        first = " ".join(t for _, t in chunks[:2])[:700]
        m = re.search(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})", first)
        d = None
        if m:
            try: d = datetime(int(m[3]), int(m[2]), int(m[1])).date()
            except ValueError: pass
        db.add(models.Notice(title=doc.title, content=first, category=category, important_date=d, document_id=doc.id))
    db.commit(); rag.mark_dirty()
    return {"id": doc.id, "title": doc.title, "pages": doc.pages, "chunks": doc.chunk_count}

@router.delete("/{doc_id}", status_code=204)
def delete(doc_id: int, db: Session = Depends(get_db), _=Depends(admin_only)):
    d = db.get(models.Document, doc_id)
    if not d: raise HTTPException(404, "Document not found")
    p = os.path.join(UPLOAD_DIR, d.filename)
    if os.path.exists(p): os.remove(p)
    db.delete(d); db.commit(); rag.mark_dirty()
