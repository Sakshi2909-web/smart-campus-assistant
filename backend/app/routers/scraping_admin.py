"""Admin Scrapingdog management router: config, sources, API tests, verification, logs."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from .. import models, schemas
from ..config import settings
from ..database import SessionLocal, get_db
from ..security import admin_only
from ..services import pipeline_service
from ..services.scrapingdog_service import scrapingdog_service

router = APIRouter(prefix="/api/admin/scraping", tags=["scraping-admin"])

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


@router.get("/status")
async def scraping_status(db: Session = Depends(get_db), _=Depends(admin_only)):
    cfg = pipeline_service.ensure_college_config(db)
    conn = scrapingdog_service.status()
    account_data = None
    account_error = ""
    if scrapingdog_service.is_configured():
        acc_res = await scrapingdog_service.get_account_info(bypass_cache=False)
        if acc_res.ok and acc_res.items:
            account_data = acc_res.items[0]
        else:
            account_error = acc_res.error

    last_ok = (
        db.query(models.ScrapingLog)
        .filter(models.ScrapingLog.status.in_(("success", "cached")))
        .order_by(models.ScrapingLog.id.desc())
        .first()
    )
    failed_count = (
        db.query(func.count(models.ScrapingLog.id))
        .filter(models.ScrapingLog.status == "failed")
        .scalar()
        or 0
    )

    counts: dict[str, dict[str, int]] = {}
    for key, Model in _MODEL_MAP.items():
        pending = db.query(func.count(Model.id)).filter(Model.verification_status == "pending").scalar() or 0
        approved = db.query(func.count(Model.id)).filter(Model.verification_status == "approved").scalar() or 0
        rejected = db.query(func.count(Model.id)).filter(Model.verification_status == "rejected").scalar() or 0
        counts[key] = {
            "pending": int(pending),
            "approved": int(approved),
            "rejected": int(rejected),
            "total": int(pending + approved + rejected),
        }

    return {
        "connection": conn,
        "account": account_data,
        "account_error": account_error,
        "last_successful_scrape": last_ok.created_at.isoformat() if last_ok else None,
        "failed_requests": int(failed_count),
        "sources_count": int(db.query(func.count(models.ScrapedSource.id)).scalar() or 0),
        "credits_used_today": pipeline_service.get_today_credits_used(db),
        "daily_credit_limit": cfg.daily_credit_limit,
        "max_credits_per_run": cfg.max_credits_per_run,
        "scheduler": {
            **pipeline_service.scheduler_status(),
            "auto_scrape_enabled": cfg.auto_scrape_enabled,
            "interval_minutes": cfg.scraping_interval_minutes,
        },
        "counts": counts,
    }


@router.get("/config")
def get_config(db: Session = Depends(get_db), _=Depends(admin_only)):
    cfg = pipeline_service.ensure_college_config(db)
    return _serialize(cfg)


@router.put("/config")
def update_config(body: schemas.CollegeConfigIn, db: Session = Depends(get_db), _=Depends(admin_only)):
    cfg = pipeline_service.ensure_college_config(db)
    for k, v in body.model_dump().items():
        setattr(cfg, k, v.strip() if isinstance(v, str) else v)
    cfg.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(cfg)
    pipeline_service.sync_college_sources(db, cfg)
    pipeline_service.reschedule_pipeline(cfg.scraping_interval_minutes)
    return _serialize(cfg)


@router.post("/config/generate-sources")
def generate_sources(db: Session = Depends(get_db), _=Depends(admin_only)):
    cfg = pipeline_service.ensure_college_config(db)
    rows = pipeline_service.sync_college_sources(db, cfg)
    return [_serialize(r) for r in rows]


@router.get("/sources")
def list_sources(db: Session = Depends(get_db), _=Depends(admin_only)):
    rows = db.query(models.ScrapedSource).order_by(models.ScrapedSource.id.asc()).all()
    return [_serialize(r) for r in rows]


@router.post("/sources", status_code=201)
def create_source(body: schemas.ScrapedSourceIn, db: Session = Depends(get_db), _=Depends(admin_only)):
    src = models.ScrapedSource(**body.model_dump(), is_custom=True)
    db.add(src)
    db.commit()
    db.refresh(src)
    return _serialize(src)


@router.put("/sources/{sid}")
def update_source(sid: int, body: schemas.ScrapedSourceIn, db: Session = Depends(get_db), _=Depends(admin_only)):
    src = db.get(models.ScrapedSource, sid)
    if not src:
        raise HTTPException(404, "Source not found")
    for k, v in body.model_dump().items():
        setattr(src, k, v)
    db.commit()
    db.refresh(src)
    return _serialize(src)


@router.delete("/sources/{sid}", status_code=204)
def delete_source(sid: int, db: Session = Depends(get_db), _=Depends(admin_only)):
    src = db.get(models.ScrapedSource, sid)
    if not src:
        raise HTTPException(404, "Source not found")
    db.delete(src)
    db.commit()


async def _run_pipeline_bg(source_ids: list[int] | None) -> None:
    with SessionLocal() as bg_db:
        await pipeline_service.run_pipeline(bg_db, trigger="manual", source_ids=source_ids)


@router.post("/run")
async def run_now(body: schemas.RunPipelineIn | None = None, db: Session = Depends(get_db), _=Depends(admin_only)):
    ids = body.source_ids if body else None
    run_in_bg = body.background if body else True
    if not run_in_bg:
        return await pipeline_service.run_pipeline(db, trigger="manual", source_ids=ids)
    if pipeline_service._pipeline_lock.locked():
        return {"status": "busy", "message": "A scraping run is already in progress."}
    if not scrapingdog_service.is_configured():
        return {"status": "unconfigured", "message": "SCRAPINGDOG_API_KEY is not set."}
    asyncio.create_task(_run_pipeline_bg(ids))
    return {
        "status": "started",
        "message": "Scraping pipeline started in background. Click Refresh in ~20 seconds to view results and logs.",
    }


@router.post("/test/{api_type}")
async def test_api(
    api_type: str,
    body: schemas.TestApiIn | None = None,
    db: Session = Depends(get_db),
    _=Depends(admin_only),
):
    cfg = pipeline_service.ensure_college_config(db)
    q_or_url = (body.query_or_url if body else "").strip()
    college = (cfg.college_name or "").strip()

    if api_type == "account":
        res = await scrapingdog_service.get_account_info(bypass_cache=True)
    elif api_type == "google_search":
        q = q_or_url or (f"{college} upcoming events" if college else "college hackathon workshop India")
        res = await scrapingdog_service.google_search(q, country=cfg.country, domain=cfg.google_domain, bypass_cache=True)
    elif api_type == "google_news":
        q = q_or_url or (f"{college} announcements" if college else "higher education technology placement India")
        res = await scrapingdog_service.google_news(q, country=cfg.country, bypass_cache=True)
    elif api_type == "google_jobs":
        q = q_or_url or "Python Developer Internship"
        res = await scrapingdog_service.google_jobs(q, country=cfg.country, domain=cfg.google_domain, bypass_cache=True)
    elif api_type == "web_scrape":
        target = q_or_url or (cfg.official_website or "").strip()
        if not target:
            raise HTTPException(400, "Provide a public URL or configure the official college website first.")
        if not target.startswith(("http://", "https://")):
            target = "https://" + target
        extra_domains = pipeline_service._allowed_domains_for_config(cfg)
        res = await scrapingdog_service.scrape_webpage(
            target,
            dynamic=body.dynamic if body else False,
            wait=body.wait if body else 0,
            formats=body.formats if body else "",
            extra_allowed_domains=extra_domains,
            enforce_allowlist=bool(extra_domains or settings.SCRAPE_ALLOWED_DOMAINS),
            bypass_cache=True,
        )
    else:
        raise HTTPException(400, f"Unsupported Scrapingdog API type: {api_type}")

    db.add(
        models.ScrapingLog(
            api_type=res.api_type,
            endpoint=res.endpoint,
            query_or_url=q_or_url or api_type,
            status="success" if res.ok else "failed",
            http_status=res.http_status,
            items_found=len(res.items),
            items_saved=0,
            duplicates_skipped=0,
            credits_estimated=res.credits_estimated,
            error_message=res.error,
            duration_ms=res.duration_ms,
            raw_snippet=json.dumps(res.items[:2])[:500] if res.items else "",
        )
    )
    db.commit()

    return {
        "ok": res.ok,
        "api_type": res.api_type,
        "endpoint": res.endpoint,
        "http_status": res.http_status,
        "credits_estimated": res.credits_estimated,
        "duration_ms": res.duration_ms,
        "items_count": len(res.items),
        "items_preview": res.items[:5],
        "error": res.error,
        "requires_credentials": res.requires_credentials,
        "requires_subscription": res.requires_subscription,
    }


@router.get("/items")
def list_scraped_items(
    kind: str = "events",
    status: str = "all",
    q: str = "",
    db: Session = Depends(get_db),
    _=Depends(admin_only),
):
    Model = _MODEL_MAP.get(kind)
    if not Model:
        raise HTTPException(400, "Invalid kind. Use events, jobs, news, or notices.")
    qs = db.query(Model)
    if status != "all":
        qs = qs.filter(Model.verification_status == status)
    if q.strip():
        like = f"%{q.strip()}%"
        qs = qs.filter(or_(Model.title.ilike(like), Model.description.ilike(like), Model.source_name.ilike(like)))
    rows = qs.order_by(Model.id.desc()).limit(150).all()
    return [_serialize(r) for r in rows]


@router.post("/items/{kind}/{item_id}/verify")
def verify_item(
    kind: str,
    item_id: int,
    body: schemas.VerifyItemIn,
    db: Session = Depends(get_db),
    admin=Depends(admin_only),
):
    Model = _MODEL_MAP.get(kind)
    if not Model:
        raise HTTPException(400, "Invalid kind")
    item = db.get(Model, item_id)
    if not item:
        raise HTTPException(404, "Item not found")

    prev_status = item.verification_status
    item.verification_status = body.status
    item.reviewed_at = datetime.utcnow()
    item.reviewed_by = admin.email

    if body.status == "approved" and prev_status != "approved":
        already_notified = (
            db.query(models.Notification.id)
            .filter_by(target_type=Model.__tablename__, target_id=item.id)
            .first()
        )
        if not already_notified:
            cat_label = kind.rstrip("s")
            db.add(
                models.Notification(
                    title=item.title[:300],
                    message=(item.description or item.title)[:400],
                    category=cat_label,
                    source_url=item.source_url,
                    target_type=Model.__tablename__,
                    target_id=item.id,
                )
            )
    db.commit()
    db.refresh(item)
    return _serialize(item)


@router.delete("/items/{kind}/{item_id}", status_code=204)
def delete_item(kind: str, item_id: int, db: Session = Depends(get_db), _=Depends(admin_only)):
    Model = _MODEL_MAP.get(kind)
    if not Model:
        raise HTTPException(400, "Invalid kind")
    item = db.get(Model, item_id)
    if not item:
        raise HTTPException(404, "Item not found")
    db.delete(item)
    db.commit()


@router.get("/logs")
def list_logs(
    status: str = "all",
    api_type: str = "",
    limit: int = 100,
    db: Session = Depends(get_db),
    _=Depends(admin_only),
):
    qs = db.query(models.ScrapingLog)
    if status != "all":
        qs = qs.filter(models.ScrapingLog.status == status)
    if api_type:
        qs = qs.filter(models.ScrapingLog.api_type == api_type)
    rows = qs.order_by(models.ScrapingLog.id.desc()).limit(min(limit, 300)).all()
    return [_serialize(r) for r in rows]
