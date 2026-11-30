"""Automated background scraping pipeline, normalization, deduplication, and APScheduler."""

from __future__ import annotations

import asyncio
import json
import logging
import re
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..config import settings
from ..database import SessionLocal
from .. import models
from .scrapingdog_service import (
    CREDIT_COSTS,
    ScrapingdogResult,
    canonicalize_url,
    content_fingerprint,
    scrapingdog_service,
)

log = logging.getLogger("pipeline")

_pipeline_lock = asyncio.Lock()
_scheduler: AsyncIOScheduler | None = None
_JOB_ID = "scrapingdog_campus_pipeline"


def _split_csv(val: str) -> list[str]:
    return [x.strip() for x in (val or "").split(",") if x.strip()]


def ensure_college_config(db: Session) -> models.CollegeConfig:
    cfg = db.query(models.CollegeConfig).first()
    if not cfg:
        cfg = models.CollegeConfig(
            college_name="",
            official_website="",
            departments="MCA, BCA, CSE, AI/ML",
            search_keywords="Python, Java, AI/ML, Hackathon, Workshop, Placement, Internship",
            country="in",
            google_domain="google.co.in",
            scraping_interval_minutes=settings.SCRAPINGDOG_DEFAULT_INTERVAL_MINUTES,
            max_credits_per_run=settings.SCRAPINGDOG_MAX_CREDITS_PER_RUN,
            daily_credit_limit=settings.SCRAPINGDOG_DAILY_CREDIT_LIMIT,
            auto_scrape_enabled=False,
        )
        db.add(cfg)
        db.commit()
        db.refresh(cfg)
    return cfg


def build_college_source_specs(cfg: models.CollegeConfig) -> list[dict[str, str]]:
    """Generate dynamic, non-hardcoded search queries & scrape targets from CollegeConfig."""
    specs: list[dict[str, str]] = []
    college = (cfg.college_name or "").strip()
    website = (cfg.official_website or "").strip()
    depts = _split_csv(cfg.departments)
    keywords = _split_csv(cfg.search_keywords)

    if college:
        specs.extend(
            [
                {"name": f"{college} — Upcoming Events", "source_type": "google_search", "category": "events", "query_or_url": f"{college} upcoming events"},
                {"name": f"{college} — Hackathons", "source_type": "google_search", "category": "events", "query_or_url": f"{college} hackathon"},
                {"name": f"{college} — Workshops & Seminars", "source_type": "google_search", "category": "events", "query_or_url": f"{college} workshop"},
                {"name": f"{college} — Placement Drive", "source_type": "google_search", "category": "jobs", "query_or_url": f"{college} placement drive"},
                {"name": f"{college} — Internship Opportunities", "source_type": "google_search", "category": "jobs", "query_or_url": f"{college} internship opportunities"},
                {"name": f"{college} — Academic Calendar", "source_type": "google_search", "category": "notices", "query_or_url": f"{college} academic calendar"},
                {"name": f"{college} — Examination Notice", "source_type": "google_search", "category": "notices", "query_or_url": f"{college} examination notice"},
                {"name": f"{college} — News & Announcements", "source_type": "google_news", "category": "news", "query_or_url": f"{college}"},
            ]
        )

    if website:
        if not website.startswith(("http://", "https://")):
            website = "https://" + website
        specs.append(
            {
                "name": f"Official Website ({urlparse(website).hostname or website})",
                "source_type": "web_scrape",
                "category": "notices",
                "query_or_url": website,
            }
        )

    # Skill/department-driven Google Jobs discovery (capped to keep credit usage predictable)
    job_skills = [k for k in keywords if k.lower() not in ("hackathon", "workshop", "seminar", "event", "placement", "internship")]
    for skill in job_skills[:3]:
        specs.append(
            {
                "name": f"Jobs & Internships — {skill}",
                "source_type": "google_jobs",
                "category": "jobs",
                "query_or_url": f"{skill} internship fresher jobs",
            }
        )
    if depts:
        dept_str = " ".join(depts[:2])
        specs.append(
            {
                "name": f"Campus Placements — {dept_str}",
                "source_type": "google_jobs",
                "category": "jobs",
                "query_or_url": f"{dept_str} fresher jobs internship",
            }
        )

    specs.append(
        {
            "name": "Education & Placement News",
            "source_type": "google_news",
            "category": "news",
            "query_or_url": f"{college + ' ' if college else ''}higher education placement technology news".strip(),
        }
    )
    return specs


def sync_college_sources(db: Session, cfg: models.CollegeConfig) -> list[models.ScrapedSource]:
    """Replace auto-generated sources cleanly while preserving admin custom sources."""
    specs = build_college_source_specs(cfg)
    existing_auto = db.query(models.ScrapedSource).filter_by(is_custom=False).all()
    by_key = {(s.source_type, s.query_or_url): s for s in existing_auto}
    wanted_keys = {(sp["source_type"], sp["query_or_url"]) for sp in specs}

    for s in existing_auto:
        if (s.source_type, s.query_or_url) not in wanted_keys:
            db.delete(s)

    for sp in specs:
        key = (sp["source_type"], sp["query_or_url"])
        if key in by_key:
            by_key[key].name = sp["name"]
            by_key[key].category = sp["category"]
        else:
            db.add(
                models.ScrapedSource(
                    name=sp["name"],
                    source_type=sp["source_type"],
                    category=sp["category"],
                    query_or_url=sp["query_or_url"],
                    is_active=True,
                    is_custom=False,
                )
            )
    db.commit()
    return db.query(models.ScrapedSource).order_by(models.ScrapedSource.id.asc()).all()


def get_today_credits_used(db: Session) -> int:
    today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    total = (
        db.query(func.coalesce(func.sum(models.ScrapingLog.credits_estimated), 0))
        .filter(models.ScrapingLog.created_at >= today_start)
        .scalar()
    )
    return int(total or 0)


def _match_skills(text: str, cfg: models.CollegeConfig) -> str:
    low = (text or "").lower()
    tokens = _split_csv(cfg.search_keywords) + _split_csv(cfg.departments)
    matched = []
    for t in tokens:
        if t.lower() in low and t not in matched:
            matched.append(t)
    return ", ".join(matched)[:300]


def _classify_target(source_type: str, source_category: str, item: dict[str, Any]) -> tuple[str, str]:
    """Return (target_table_key, normalized_category)."""
    text = f"{item.get('title', '')} {item.get('description', '')}".lower()
    if source_type == "google_jobs":
        cat = "internship" if "intern" in text else "placement"
        return "jobs", cat
    if source_type == "google_news":
        if any(w in text for w in ("placement", "hiring", "recruit", "job", "internship")):
            return "news", "placement"
        if any(w in text for w in ("ai", "tech", "software", "python", "hackathon")):
            return "news", "technology"
        return "news", "education"

    # google_search or web_scrape
    if any(w in text for w in ("hackathon", "coding competition", "ideathon")):
        return "events", "hackathon"
    if any(w in text for w in ("workshop", "seminar", "webinar", "bootcamp")):
        return "events", "workshop"
    if any(w in text for w in ("internship", "placement", "recruitment", "campus drive", "hiring")):
        cat = "internship" if "intern" in text else "placement"
        return "jobs", cat
    if any(w in text for w in ("calendar", "timetable", "time table")):
        return "notices", "calendar"
    if any(w in text for w in ("exam", "examination", "admit card", "result")):
        return "notices", "examination"
    if any(w in text for w in ("faculty", "professor", "hod", "department")):
        return "notices", "faculty"
    if any(w in text for w in ("notice", "circular", "announcement", "admission")):
        return "notices", "notice"
    if source_category == "events" or "event" in text or "fest" in text:
        return "events", "event"
    if source_category == "jobs":
        return "jobs", "placement"
    return "notices", "notice"


def _store_items(
    db: Session,
    source_type: str,
    source_category: str,
    items: list[dict[str, Any]],
    cfg: models.CollegeConfig,
) -> tuple[int, int]:
    """Normalize and insert deduplicated items with verification_status='pending'."""
    model_map = {
        "events": models.ScrapedEvent,
        "jobs": models.ScrapedJob,
        "news": models.ScrapedNews,
        "notices": models.ScrapedNotice,
    }
    saved = 0
    dupes = 0
    seen_canon: set[str] = set()
    seen_fp: set[str] = set()

    for raw in items:
        title = (raw.get("title") or "").strip()[:300]
        url = (raw.get("source_url") or "").strip()[:1000]
        if not title or not url:
            continue
        desc = (raw.get("description") or "").strip()
        canon = (raw.get("canonical_url") or canonicalize_url(url))[:1000]
        fp = content_fingerprint(title, canon, desc)

        if canon in seen_canon or fp in seen_fp:
            dupes += 1
            continue

        target_key, norm_cat = _classify_target(source_type, source_category, raw)
        Model = model_map[target_key]

        exists = (
            db.query(Model.id)
            .filter((Model.canonical_url == canon) | (Model.content_fingerprint == fp))
            .first()
        )
        if exists:
            dupes += 1
            seen_canon.add(canon)
            seen_fp.add(fp)
            continue

        seen_canon.add(canon)
        seen_fp.add(fp)

        common = dict(
            title=title,
            description=desc,
            source_url=url,
            canonical_url=canon,
            content_fingerprint=fp,
            source_name=(raw.get("source_name") or "")[:200],
            published_date=(raw.get("published_date") or "")[:100],
            category=norm_cat,
            verification_status="pending",
            raw_response_ref=(raw.get("raw_response_ref") or "")[:1000],
        )

        if Model is models.ScrapedEvent:
            db.add(models.ScrapedEvent(**common, organizer=(cfg.college_name or "")[:200]))
        elif Model is models.ScrapedJob:
            skills = _match_skills(f"{title} {desc}", cfg)
            db.add(
                models.ScrapedJob(
                    **common,
                    company_name=(raw.get("company_name") or raw.get("source_name") or "")[:200],
                    location=(raw.get("location") or "")[:200],
                    job_type=(raw.get("job_type") or norm_cat)[:80],
                    skills_matched=skills,
                    apply_url=(raw.get("apply_url") or url)[:1000],
                )
            )
        elif Model is models.ScrapedNews:
            db.add(
                models.ScrapedNews(
                    **common,
                    author=(raw.get("author") or "")[:200],
                    image_url=(raw.get("image_url") or "")[:1000],
                )
            )
        else:
            db.add(models.ScrapedNotice(**common))
        saved += 1

    db.flush()
    return saved, dupes


def _allowed_domains_for_config(cfg: models.CollegeConfig) -> list[str]:
    domains: list[str] = []
    if cfg.official_website:
        site = cfg.official_website.strip()
        if not site.startswith(("http://", "https://")):
            site = "https://" + site
        host = (urlparse(site).hostname or "").lower()
        if host:
            domains.append(host)
    return domains


async def run_pipeline(
    db: Session,
    *,
    trigger: str = "manual",
    source_ids: list[int] | None = None,
) -> dict[str, Any]:
    """Execute Scrapingdog discovery pipeline in the background and persist verified-pending records."""
    if _pipeline_lock.locked():
        return {"status": "busy", "message": "A scraping run is already in progress."}

    async with _pipeline_lock:
        cfg = ensure_college_config(db)
        if not scrapingdog_service.is_configured():
            log_row = models.ScrapingLog(
                api_type="pipeline",
                endpoint="pipeline",
                query_or_url=trigger,
                status="skipped",
                error_message="SCRAPINGDOG_API_KEY is not configured.",
            )
            db.add(log_row)
            db.commit()
            return {"status": "unconfigured", "message": "SCRAPINGDOG_API_KEY is not set."}

        sources_q = db.query(models.ScrapedSource).filter_by(is_active=True)
        if source_ids:
            sources_q = sources_q.filter(models.ScrapedSource.id.in_(source_ids))
        sources = sources_q.order_by(models.ScrapedSource.id.asc()).all()
        if not sources and not source_ids:
            sources = [s for s in sync_college_sources(db, cfg) if s.is_active]

        # Prioritize never-scraped and least-recently-scraped sources so credit caps rotate fairly
        sources.sort(key=lambda s: (s.last_scraped_at is not None, s.last_scraped_at or datetime.min, s.id))

        today_used = get_today_credits_used(db)
        run_credits = 0
        total_found = 0
        total_saved = 0
        total_dupes = 0
        failed_count = 0
        executed = 0
        extra_domains = _allowed_domains_for_config(cfg)

        for src in sources:
            est_cost = CREDIT_COSTS.get(src.source_type, 5)
            if today_used + run_credits + est_cost > cfg.daily_credit_limit:
                db.add(
                    models.ScrapingLog(
                        source_id=src.id,
                        api_type=src.source_type,
                        endpoint="budget_guard",
                        query_or_url=src.query_or_url,
                        status="skipped",
                        error_message=f"Daily credit limit ({cfg.daily_credit_limit}) reached.",
                    )
                )
                db.commit()
                continue
            if run_credits + est_cost > cfg.max_credits_per_run:
                db.add(
                    models.ScrapingLog(
                        source_id=src.id,
                        api_type=src.source_type,
                        endpoint="budget_guard",
                        query_or_url=src.query_or_url,
                        status="skipped",
                        error_message=f"Per-run credit limit ({cfg.max_credits_per_run}) reached.",
                    )
                )
                db.commit()
                continue

            res: ScrapingdogResult
            if src.source_type == "google_search":
                res = await scrapingdog_service.google_search(
                    src.query_or_url, country=cfg.country, domain=cfg.google_domain
                )
            elif src.source_type == "google_news":
                res = await scrapingdog_service.google_news(src.query_or_url, country=cfg.country)
            elif src.source_type == "google_jobs":
                res = await scrapingdog_service.google_jobs(
                    src.query_or_url, country=cfg.country, domain=cfg.google_domain
                )
            elif src.source_type == "web_scrape":
                res = await scrapingdog_service.scrape_webpage(
                    src.query_or_url,
                    extra_allowed_domains=extra_domains,
                    enforce_allowlist=bool(extra_domains or settings.SCRAPE_ALLOWED_DOMAINS),
                )
            else:
                continue

            executed += 1
            saved = 0
            dupes = 0
            if res.ok:
                saved, dupes = _store_items(db, src.source_type, src.category, res.items, cfg)
                total_found += len(res.items)
                total_saved += saved
                total_dupes += dupes
                run_credits += res.credits_estimated
                src.last_scraped_at = datetime.utcnow()
                src.last_status = "cached" if res.cached else "success"
                log_status = "cached" if res.cached else "success"
            else:
                failed_count += 1
                src.last_scraped_at = datetime.utcnow()
                src.last_status = "failed"
                log_status = "failed"

            db.add(
                models.ScrapingLog(
                    source_id=src.id,
                    api_type=res.api_type,
                    endpoint=res.endpoint,
                    query_or_url=src.query_or_url,
                    status=log_status,
                    http_status=res.http_status,
                    items_found=len(res.items),
                    items_saved=saved,
                    duplicates_skipped=dupes,
                    credits_estimated=res.credits_estimated,
                    error_message=res.error,
                    duration_ms=res.duration_ms,
                    raw_snippet=json.dumps(res.items[:2])[:500] if res.items else "",
                )
            )
            db.commit()

            if res.requires_credentials or res.requires_subscription:
                break

        return {
            "status": "completed",
            "trigger": trigger,
            "sources_executed": executed,
            "items_found": total_found,
            "items_saved": total_saved,
            "duplicates_skipped": total_dupes,
            "failed_requests": failed_count,
            "credits_estimated": run_credits,
        }


async def _scheduled_job() -> None:
    try:
        with SessionLocal() as db:
            cfg = ensure_college_config(db)
            if not cfg.auto_scrape_enabled:
                return
            await run_pipeline(db, trigger="scheduler")
    except Exception:
        log.exception("Scheduled Scrapingdog pipeline failed")


def start_scheduler() -> None:
    global _scheduler
    if not settings.SCRAPINGDOG_SCHEDULER_ENABLED:
        return
    if _scheduler and _scheduler.running:
        return
    with SessionLocal() as db:
        cfg = ensure_college_config(db)
        interval = max(15, int(cfg.scraping_interval_minutes or settings.SCRAPINGDOG_DEFAULT_INTERVAL_MINUTES))

    _scheduler = AsyncIOScheduler(timezone=timezone.utc)
    _scheduler.add_job(
        _scheduled_job,
        trigger="interval",
        minutes=interval,
        id=_JOB_ID,
        replace_existing=True,
        coalesce=True,
        max_instances=1,
    )
    _scheduler.start()
    log.info("APScheduler started (interval=%d min)", interval)


def reschedule_pipeline(minutes: int) -> None:
    if not _scheduler or not _scheduler.running:
        return
    interval = max(15, int(minutes))
    _scheduler.reschedule_job(_JOB_ID, trigger="interval", minutes=interval)
    log.info("APScheduler interval updated to %d min", interval)


def scheduler_status() -> dict[str, Any]:
    if not _scheduler:
        return {"running": False, "next_run": None}
    job = _scheduler.get_job(_JOB_ID)
    next_run = job.next_run_time.isoformat() if job and job.next_run_time else None
    return {"running": bool(_scheduler.running), "next_run": next_run}


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
    _scheduler = None
