from datetime import datetime, timedelta
import bcrypt, jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from .config import settings
from .database import get_db
from . import models

bearer = HTTPBearer(auto_error=False)

def hash_pw(p: str) -> str:
    return bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode()

def verify_pw(p: str, h: str) -> bool:
    try: return bcrypt.checkpw(p.encode(), h.encode())
    except ValueError: return False

def make_token(uid: int, role: str) -> str:
    exp = datetime.utcnow() + timedelta(hours=12)
    return jwt.encode({"sub": str(uid), "role": role, "exp": exp}, settings.JWT_SECRET, algorithm="HS256")

def current_user(cred: HTTPAuthorizationCredentials = Depends(bearer), db: Session = Depends(get_db)):
    if not cred: raise HTTPException(401, "Not authenticated")
    try:
        data = jwt.decode(cred.credentials, settings.JWT_SECRET, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(401, "Session expired. Please log in again.")
    model = models.Admin if data["role"] == "admin" else models.Student
    user = db.get(model, int(data["sub"]))
    if not user: raise HTTPException(401, "Account not found")
    user.role = data["role"]
    return user

def student_only(user=Depends(current_user)):
    if user.role != "student": raise HTTPException(403, "Student account required")
    return user

def admin_only(user=Depends(current_user)):
    if user.role != "admin": raise HTTPException(403, "Admin access required")
    return user
