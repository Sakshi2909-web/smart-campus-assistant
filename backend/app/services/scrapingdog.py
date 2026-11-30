"""Backwards-compatible wrapper around scrapingdog_service for synchronous callers."""

from __future__ import annotations

import asyncio
from typing import Any

from .scrapingdog_service import scrapingdog_service


def enabled() -> bool:
    return scrapingdog_service.is_available()


def status() -> dict[str, Any]:
    return scrapingdog_service.status()


def _run_sync(coro):
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    return None


def google_search(query: str, n: int = 5) -> list[dict[str, str]]:
    res = _run_sync(scrapingdog_service.google_search(query, limit=n))
    if not res or not res.ok:
        return []
    return [
        {"title": i["title"], "url": i["source_url"], "snippet": i["description"]}
        for i in res.items[:n]
    ]


def google_news(query: str, n: int = 5) -> list[dict[str, str]]:
    res = _run_sync(scrapingdog_service.google_news(query, limit=n))
    if not res or not res.ok:
        return []
    return [
        {"title": i["title"], "url": i["source_url"], "snippet": i["description"]}
        for i in res.items[:n]
    ]


def scrape_page(url: str, max_chars: int = 3000) -> str:
    res = _run_sync(scrapingdog_service.scrape_webpage(url))
    if not res or not res.ok or not res.items:
        return ""
    return (res.items[0].get("description") or "")[:max_chars]


def gather(query: str, want_news: bool = False) -> list[dict[str, str]]:
    """Return web snippets (title, url, snippet) for the query; [] if unavailable."""
    items = google_news(query) if want_news else google_search(query)
    if not items and want_news:
        items = google_search(query)
    if items:
        body = scrape_page(items[0]["url"])
        if body:
            items[0]["snippet"] = body
    return items[:4]
