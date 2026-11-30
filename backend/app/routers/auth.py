from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..database import get_db
from ..schemas import RegisterIn, LoginIn
from ..security import hash_pw, verify_pw, make_token, current_user
from .. import models

router = APIRouter(prefix="/api/auth", tags=["auth"])

def _out(u, role):
    return {"id": u.id, "name": u.name, "email": u.email, "role": role,
            "department": getattr(u, "department", ""), "year": getattr(u, "year", None),
            "roll_no": getattr(u, "roll_no", "")}

@router.post("/register", status_code=201)
def register(body: RegisterIn, db: Session = Depends(get_db)):
    email = body.email.lower()
    if db.query(models.Student).filter_by(email=email).first():
        raise HTTPException(409, "An account with this email already exists")
    s = models.Student(name=body.name.strip(), email=email, password_hash=hash_pw(body.password),
                       roll_no=body.roll_no, department=body.department, year=body.year)
    db.add(s); db.commit(); db.refresh(s)
    return {"token": make_token(s.id, "student"), "user": _out(s, "student")}

@router.post("/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    s = db.query(models.Student).filter_by(email=body.email.lower()).first()
    if not s or not verify_pw(body.password, s.password_hash):
        raise HTTPException(401, "Incorrect email or password")
    return {"token": make_token(s.id, "student"), "user": _out(s, "student")}

@router.post("/admin/login")
def admin_login(body: LoginIn, db: Session = Depends(get_db)):
    a = db.query(models.Admin).filter_by(email=body.email.lower()).first()
    if not a or not verify_pw(body.password, a.password_hash):
        raise HTTPException(401, "Incorrect admin email or password")
    return {"token": make_token(a.id, "admin"), "user": _out(a, "admin")}

@router.get("/me")
def me(user=Depends(current_user)):
    return _out(user, user.role)
