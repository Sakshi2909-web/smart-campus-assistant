from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session
from ..database import get_db
from ..security import admin_only
from .. import models

router = APIRouter(prefix="/api/admin", tags=["admin"])

@router.get("/stats")
def stats(db: Session = Depends(get_db), _=Depends(admin_only)):
    c = lambda m: db.query(func.count(m.id)).scalar()
    return {"students": c(models.Student), "notices": c(models.Notice), "events": c(models.Event),
            "documents": c(models.Document), "chats": c(models.ChatMessage)}

@router.get("/students")
def students(db: Session = Depends(get_db), _=Depends(admin_only)):
    return [{"id": s.id, "name": s.name, "email": s.email, "roll_no": s.roll_no, "department": s.department,
             "year": s.year, "created_at": s.created_at.isoformat()} for s in db.query(models.Student).order_by(models.Student.id.desc())]

@router.delete("/students/{sid}", status_code=204)
def delete_student(sid: int, db: Session = Depends(get_db), _=Depends(admin_only)):
    s = db.get(models.Student, sid)
    if not s: raise HTTPException(404, "Student not found")
    db.delete(s); db.commit()

@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db), _=Depends(admin_only)):
    return stats(db)
