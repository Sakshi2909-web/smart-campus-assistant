"""Notices, events, academic info, campus services: read for any user, write for admins."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session
from ..database import get_db
from ..security import current_user, admin_only
from .. import models, schemas

router = APIRouter(prefix="/api", tags=["content"])

def serialize(o):
    return {c.name: (v.isoformat() if hasattr(v := getattr(o, c.name), "isoformat") else v) for c in o.__table__.columns}

def crud(path, Model, Schema, order, search_cols=(), filters=()):
    @router.get(f"/{path}", name=f"list_{path}")
    def list_(q: str = "", category: str = "", kind: str = "", db: Session = Depends(get_db), _=Depends(current_user)):
        qs = db.query(Model)
        if q and search_cols:
            qs = qs.filter(or_(*[getattr(Model, c).ilike(f"%{q}%") for c in search_cols]))
        if category and hasattr(Model, "category"): qs = qs.filter(Model.category == category)
        if kind and hasattr(Model, "kind"): qs = qs.filter(Model.kind == kind)
        return [serialize(o) for o in qs.order_by(order(Model)).all()]

    @router.post(f"/{path}", status_code=201, name=f"create_{path}")
    def create(body: Schema, db: Session = Depends(get_db), _=Depends(admin_only)):
        o = Model(**body.model_dump()); db.add(o); db.commit(); db.refresh(o); return serialize(o)

    @router.put(f"/{path}/{{item_id}}", name=f"update_{path}")
    def update(item_id: int, body: Schema, db: Session = Depends(get_db), _=Depends(admin_only)):
        o = db.get(Model, item_id)
        if not o: raise HTTPException(404, "Not found")
        for k, v in body.model_dump().items(): setattr(o, k, v)
        if hasattr(o, "is_sample"): o.is_sample = False
        db.commit(); return serialize(o)

    @router.delete(f"/{path}/{{item_id}}", status_code=204, name=f"delete_{path}")
    def delete(item_id: int, db: Session = Depends(get_db), _=Depends(admin_only)):
        o = db.get(Model, item_id)
        if not o: raise HTTPException(404, "Not found")
        db.delete(o); db.commit()

M = models
crud("notices", M.Notice, schemas.NoticeIn, lambda m: m.created_at.desc(), ("title", "content"))
crud("events", M.Event, schemas.EventIn, lambda m: m.event_date.asc(), ("title", "description", "venue"))
crud("academics", M.AcademicInfo, schemas.AcademicIn, lambda m: m.due_date.asc(), ("title", "details"))
crud("services", M.CampusService, schemas.ServiceIn, lambda m: m.name.asc(), ("name", "details"))
