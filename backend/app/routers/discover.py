"""Student-facing verified discoveries & notifications router (serves ONLY approved records)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db
from ..security import current_user, student_only

router = APIRouter(prefix="/api/discover", tags=["discover"])

_MODEL_MAP = {
    "events": models.ScrapedEvent,
    "jobs": models.ScrapedJob,
    "news": models.ScrapedNews,
    "notices": models.ScrapedNotice,
}


def _serialize(obj: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for col in obj.__table__.columns:
        val = getattr(obj, col.name)
        out[col.name] = val.isoformat() if hasattr(val, "isoformat") else val
    return out


@router.get("/notifications")
def list_notifications(db: Session = Depends(get_db), user=Depends(current_user)):
    rows = db.query(models.Notification).order_by(models.Notification.id.desc()).limit(30).all()
    read_ids: set[int] = set()
    if getattr(user, "role", "") == "student":
        read_ids = {
            r[0]
            for r in db.query(models.NotificationRead.notification_id)
            .filter(models.NotificationRead.student_id == user.id)
            .all()
        }
    items = [
        {
            **_serialize(n),
            "is_read": n.id in read_ids,
        }
        for n in rows
    ]
    unread = sum(1 for i in items if not i["is_read"])
    return {"unread_count": unread, "items": items}


@router.post("/notifications/read")
def mark_notifications_read(
    body: schemas.MarkReadIn | None = None,
    db: Session = Depends(get_db),
    user=Depends(student_only),
):
    target_ids = body.notification_ids if body and body.notification_ids else [
        r[0] for r in db.query(models.Notification.id).order_by(models.Notification.id.desc()).limit(50).all()
    ]
    existing = {
        r[0]
        for r in db.query(models.NotificationRead.notification_id)
        .filter(
            models.NotificationRead.student_id == user.id,
            models.NotificationRead.notification_id.in_(target_ids),
        )
        .all()
    }
    for nid in target_ids:
        if nid not in existing:
            db.add(models.NotificationRead(student_id=user.id, notification_id=nid))
    db.commit()
    return {"marked": len(target_ids) - len(existing)}


@router.get("/{kind}")
def list_verified(
    kind: str,
    q: str = "",
    category: str = "",
    db: Session = Depends(get_db),
    _=Depends(current_user),
):
    Model = _MODEL_MAP.get(kind)
    if not Model:
        raise HTTPException(404, "Unknown discovery category")
    qs = db.query(Model).filter(Model.verification_status == "approved")
    if category:
        qs = qs.filter(Model.category == category)
    if q.strip():
        like = f"%{q.strip()}%"
        filters = [Model.title.ilike(like), Model.description.ilike(like), Model.source_name.ilike(like)]
        if hasattr(Model, "company_name"):
            filters.append(Model.company_name.ilike(like))
        if hasattr(Model, "skills_matched"):
            filters.append(Model.skills_matched.ilike(like))
        if hasattr(Model, "location"):
            filters.append(Model.location.ilike(like))
        qs = qs.filter(or_(*filters))
    rows = qs.order_by(Model.id.desc()).limit(100).all()
    return [_serialize(r) for r in rows]
