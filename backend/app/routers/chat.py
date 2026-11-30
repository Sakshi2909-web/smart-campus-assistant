import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..database import get_db
from ..schemas import ChatIn
from ..security import student_only
from ..services import chat as chat_service, gemini, scrapingdog
from .. import models

router = APIRouter(prefix="/api/chat", tags=["chat"])

@router.post("")
def ask(body: ChatIn, db: Session = Depends(get_db), user=Depends(student_only)):
    try:
        return chat_service.respond(db, user, body.message.strip(), body.language)
    except gemini.AIUnavailable as e:
        raise HTTPException(503, str(e))

@router.get("/history")
def history(db: Session = Depends(get_db), user=Depends(student_only)):
    rows = db.query(models.ChatMessage).filter_by(student_id=user.id).order_by(models.ChatMessage.id.desc()).limit(50).all()
    return [{"id": r.id, "question": r.question, "answer": r.answer, "sources": json.loads(r.sources),
             "language": r.language, "created_at": r.created_at.isoformat()} for r in reversed(rows)]

@router.delete("/history", status_code=204)
def clear(db: Session = Depends(get_db), user=Depends(student_only)):
    db.query(models.ChatMessage).filter_by(student_id=user.id).delete(); db.commit()

@router.get("/status")
def status(_=Depends(student_only)):
    return {"gemini_configured": gemini.is_configured(), "scrapingdog": scrapingdog.status()}
