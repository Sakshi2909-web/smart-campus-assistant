"""Centralized async Scrapingdog API integration service for Smart Campus Assistant."""

from __future__ import annotations

import asyncio
import hashlib
import ipaddress
import json
import logging
import re
import time
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import parse_qsl, urlencode, urljoin, urlparse, urlunparse

import httpx
from bs4 import BeautifulSoup

from ..config import settings

log = logging.getLogger("scrapingdog")

BASE_URL = "https://api.scrapingdog.com"

# Documented credit estimates per Scrapingdog pricing docs
CREDIT_COSTS = {
    "google_search": 5,
    "google_search_advance": 10,
    "google_news": 5,
    "google_jobs": 5,
    "web_scrape": 1,
    "web_scrape_dynamic": 5,
    "account": 0,
}

_TRACKING_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "fbclid",
    "gclid",
    "mc_cid",
    "mc_eid",
    "ref",
}

_PRIVATE_HOST_NAMES = {"localhost", "127.0.0.1", "0.0.0.0", "::1"}


@dataclass
class ScrapingdogResult:
    ok: bool
    api_type: str
    endpoint: str
    items: list[dict[str, Any]] = field(default_factory=list)
    raw_data: Any = None
    http_status: int | None = None
    cached: bool = False
    credits_estimated: int = 0
    duration_ms: int = 0
    error: str = ""
    requires_credentials: bool = False
    requires_subscription: bool = False


def canonicalize_url(url: str) -> str:
    """Normalize a URL for reliable duplicate detection."""
    raw = (url or "").strip()
    if not raw:
        return ""
    try:
        parsed = urlparse(raw)
        scheme = (parsed.scheme or "https").lower()
        netloc = parsed.netloc.lower()
        if netloc.startswith("www."):
            netloc = netloc[4:]
        path = re.sub(r"/{2,}", "/", parsed.path or "/")
        if path != "/" and path.endswith("/"):
            path = path[:-1]
        filtered_qs = [
            (k, v)
            for k, v in parse_qsl(parsed.query, keep_blank_values=False)
            if k.lower() not in _TRACKING_PARAMS
        ]
        query = urlencode(sorted(filtered_qs))
        return urlunparse((scheme, netloc, path, "", query, ""))
    except Exception:
        return raw.lower()


def content_fingerprint(title: str, canonical_url: str = "", description: str = "") -> str:
    """Generate a deterministic SHA-256 fingerprint for deduplication."""
    norm_title = re.sub(r"\s+", " ", (title or "").strip().lower())
    norm_url = canonicalize_url(canonical_url)
    norm_desc = re.sub(r"\s+", " ", (description or "").strip().lower())[:240]
    payload = f"{norm_title}|{norm_url}|{norm_desc}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _domain_from_url(url: str) -> str:
    try:
        host = (urlparse(url).hostname or "").lower()
        return host[4:] if host.startswith("www.") else host
    except Exception:
        return ""


def is_public_safe_url(url: str) -> tuple[bool, str]:
    """Ensure only public http/https URLs are scraped (never private networks or local files)."""
    try:
        parsed = urlparse((url or "").strip())
    except Exception:
        return False, "Invalid URL format"
    if parsed.scheme.lower() not in ("http", "https"):
        return False, "Only http and https URLs are permitted"
    host = (parsed.hostname or "").lower()
    if not host or host in _PRIVATE_HOST_NAMES or host.endswith(".local"):
        return False, "Private or local hostnames are blocked"
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            return False, "Private IP ranges are blocked"
    except ValueError:
        pass
    path_lower = (parsed.path or "").lower()
    blocked_paths = ("/login", "/signin", "/admin", "/wp-admin", "/student-portal", "/private")
    if any(path_lower.startswith(bp) for bp in blocked_paths):
        return False, "Restricted login/private paths are not scraped"
    return True, ""


def is_allowed_domain(url: str, extra_allowed_domains: list[str] | None = None) -> bool:
    """Check whether URL belongs to SCRAPE_ALLOWED_DOMAINS or configured official domains."""
    host = (urlparse(url).hostname or "").lower()
    if not host:
        return False
    allowed = [
        d.strip().lower().lstrip(".")
        for d in (settings.SCRAPE_ALLOWED_DOMAINS or "").split(",")
        if d.strip()
    ]
    if extra_allowed_domains:
        for d in extra_allowed_domains:
            d_clean = (d or "").strip().lower().lstrip(".")
            if d_clean:
                allowed.append(d_clean)
    if not allowed:
        return False
    clean_allowed = []
    for item in allowed:
        if "://" in item:
            item = (urlparse(item).hostname or "").lower()
        if item.startswith("www."):
            item = item[4:]
        if item:
            clean_allowed.append(item)
    host_no_www = host[4:] if host.startswith("www.") else host
    return any(host_no_www == d or host_no_www.endswith("." + d) for d in clean_allowed)


def _strip_html_fallback(html: str, max_chars: int = 4000) -> str:
    text = re.sub(r"<(script|style|noscript)[\s\S]*?</\1>", " ", html, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()[:max_chars]


class ScrapingdogService:
    """Centralized, async, cached, retry-safe Scrapingdog API client."""

    def __init__(self) -> None:
        self._cache: dict[str, tuple[float, Any]] = {}
        self._blocked_until: float = 0.0
        self._last_error: str = ""
        self._last_status_code: int | None = None

    @property
    def api_key(self) -> str:
        return (settings.SCRAPINGDOG_API_KEY or "").strip()

    def is_configured(self) -> bool:
        return bool(self.api_key)

    def is_available(self) -> bool:
        return self.is_configured() and time.time() >= self._blocked_until

    def clear_cache(self) -> None:
        self._cache.clear()

    def reset_backoff(self) -> None:
        self._blocked_until = 0.0
        self._last_error = ""

    def status(self) -> dict[str, Any]:
        now = time.time()
        cooldown_remaining = max(0, int(self._blocked_until - now))
        return {
            "configured": self.is_configured(),
            "available": self.is_available(),
            "cooldown_seconds": cooldown_remaining,
            "last_error": self._last_error,
            "last_http_status": self._last_status_code,
            "cache_entries": len(self._cache),
        }

    def _cache_key(self, path: str, params: dict[str, Any]) -> str:
        safe_params = sorted((k, str(v)) for k, v in params.items() if k != "api_key")
        return f"{path}:{json.dumps(safe_params)}"

    def _get_cached(self, key: str) -> tuple[bool, Any]:
        hit = self._cache.get(key)
        if hit and hit[0] > time.time():
            return True, hit[1]
        if hit:
            self._cache.pop(key, None)
        return False, None

    def _set_cached(self, key: str, data: Any, ttl: int) -> None:
        if ttl > 0:
            self._cache[key] = (time.time() + ttl, data)

    async def _request(
        self,
        api_type: str,
        path: str,
        params: dict[str, Any],
        *,
        ttl: int | None = None,
        credits_cost: int = 0,
        expect_json: bool = True,
        bypass_cache: bool = False,
    ) -> ScrapingdogResult:
        started = time.perf_counter()
        endpoint = f"{BASE_URL}{path}"
        cache_ttl = settings.SCRAPINGDOG_CACHE_TTL if ttl is None else ttl

        if not self.is_configured():
            return ScrapingdogResult(
                ok=False,
                api_type=api_type,
                endpoint=endpoint,
                error="SCRAPINGDOG_API_KEY is not configured in backend environment variables.",
                requires_credentials=True,
            )

        if time.time() < self._blocked_until and not bypass_cache:
            wait_s = int(self._blocked_until - time.time())
            return ScrapingdogResult(
                ok=False,
                api_type=api_type,
                endpoint=endpoint,
                http_status=self._last_status_code,
                error=f"Scrapingdog temporarily paused after quota/auth response ({self._last_error}). Retry in {wait_s}s.",
                requires_subscription=self._last_status_code in (402, 429),
                requires_credentials=self._last_status_code in (401, 403),
            )

        clean_params = {k: v for k, v in params.items() if v not in (None, "")}
        c_key = self._cache_key(path, clean_params)
        if not bypass_cache:
            found, cached_payload = self._get_cached(c_key)
            if found:
                return ScrapingdogResult(
                    ok=True,
                    api_type=api_type,
                    endpoint=endpoint,
                    raw_data=cached_payload,
                    http_status=200,
                    cached=True,
                    credits_estimated=0,
                    duration_ms=int((time.perf_counter() - started) * 1000),
                )

        req_params = {**clean_params, "api_key": self.api_key}
        max_retries = max(0, int(settings.SCRAPINGDOG_MAX_RETRIES))
        last_exc = ""
        last_http: int | None = None

        async with httpx.AsyncClient(timeout=settings.SCRAPINGDOG_TIMEOUT) as client:
            for attempt in range(max_retries + 1):
                try:
                    resp = await client.get(endpoint, params=req_params)
                    last_http = resp.status_code
                    self._last_status_code = resp.status_code

                    if resp.status_code == 200:
                        self._last_error = ""
                        self._blocked_until = 0.0
                        if expect_json:
                            try:
                                payload = resp.json()
                            except ValueError:
                                payload = {"raw_text": resp.text}
                        else:
                            payload = resp.text
                        if not bypass_cache:
                            self._set_cached(c_key, payload, cache_ttl)
                        return ScrapingdogResult(
                            ok=True,
                            api_type=api_type,
                            endpoint=endpoint,
                            raw_data=payload,
                            http_status=200,
                            cached=False,
                            credits_estimated=credits_cost,
                            duration_ms=int((time.perf_counter() - started) * 1000),
                        )

                    if resp.status_code in (401, 403):
                        msg = f"Authentication/access error ({resp.status_code}): check SCRAPINGDOG_API_KEY or plan access."
                        self._last_error = msg
                        self._blocked_until = time.time() + 300
                        log.warning("Scrapingdog %s auth error: %s", path, resp.status_code)
                        return ScrapingdogResult(
                            ok=False,
                            api_type=api_type,
                            endpoint=endpoint,
                            http_status=resp.status_code,
                            error=msg,
                            requires_credentials=True,
                            duration_ms=int((time.perf_counter() - started) * 1000),
                        )

                    if resp.status_code in (402, 429):
                        msg = f"Credits exhausted or rate limited ({resp.status_code})."
                        self._last_error = msg
                        self._blocked_until = time.time() + 600
                        log.warning("Scrapingdog %s quota/rate error: %s", path, resp.status_code)
                        return ScrapingdogResult(
                            ok=False,
                            api_type=api_type,
                            endpoint=endpoint,
                            http_status=resp.status_code,
                            error=msg,
                            requires_subscription=True,
                            duration_ms=int((time.perf_counter() - started) * 1000),
                        )

                    last_exc = f"HTTP {resp.status_code}: {resp.text[:240]}"
                    if resp.status_code < 500:
                        break
                except (httpx.TimeoutException, httpx.RequestError) as exc:
                    last_exc = f"{type(exc).__name__}: {exc}"
                    log.warning("Scrapingdog %s attempt %d failed: %s", path, attempt + 1, last_exc)

                if attempt < max_retries:
                    await asyncio.sleep(0.8 * (2**attempt))

        self._last_error = last_exc or "Unknown Scrapingdog error"
        return ScrapingdogResult(
            ok=False,
            api_type=api_type,
            endpoint=endpoint,
            http_status=last_http,
            error=self._last_error,
            duration_ms=int((time.perf_counter() - started) * 1000),
        )

    async def get_account_info(self, bypass_cache: bool = True) -> ScrapingdogResult:
        """Call documented Account API: GET https://api.scrapingdog.com/account."""
        res = await self._request(
            "account",
            "/account",
            {},
            ttl=60,
            credits_cost=CREDIT_COSTS["account"],
            expect_json=True,
            bypass_cache=bypass_cache,
        )
        if not res.ok or not isinstance(res.raw_data, dict):
            return res

        data = res.raw_data
        req_limit = data.get("requestLimit")
        if req_limit is None:
            req_limit = data.get("totalApiCredits")
        req_used = data.get("requestUsed")
        remaining = data.get("remainingApiCredits")
        if remaining is None and isinstance(req_limit, (int, float)) and isinstance(req_used, (int, float)):
            remaining = max(0, int(req_limit) - int(req_used))
        if req_used is None and isinstance(req_limit, (int, float)) and isinstance(remaining, (int, float)):
            req_used = max(0, int(req_limit) - int(remaining))

        concurrency_limit = data.get("concurrency_limit")
        if concurrency_limit is None:
            concurrency_limit = data.get("concurrentConnections")
        active_threads = data.get(
            "threadCount",
            data.get("concurrentRequests", data.get("activeConcurrentConnections")),
        )

        account_summary = {
            "remaining_credits": remaining,
            "request_limit": req_limit,
            "request_used": req_used,
            "concurrency_limit": concurrency_limit,
            "active_threads": active_threads,
            "validity_days": data.get("validity"),
            "pack": data.get("pack") or data.get("plan"),
            "pack_type": data.get("pack_type"),
        }
        res.items = [account_summary]
        return res

    async def google_search(
        self,
        query: str,
        *,
        country: str = "in",
        domain: str = "google.co.in",
        language: str = "en",
        page: int = 0,
        advance_search: bool = False,
        limit: int = 10,
        bypass_cache: bool = False,
    ) -> ScrapingdogResult:
        """Call documented Google Search API: GET https://api.scrapingdog.com/google."""
        params: dict[str, Any] = {
            "query": query,
            "country": country or "in",
            "domain": domain or "google.co.in",
            "language": language or "en",
            "page": str(max(0, page)),
        }
        if advance_search:
            params["advance_search"] = "true"
        cost = CREDIT_COSTS["google_search_advance"] if advance_search else CREDIT_COSTS["google_search"]
        res = await self._request(
            "google_search",
            "/google",
            params,
            credits_cost=cost,
            expect_json=True,
            bypass_cache=bypass_cache,
        )
        if not res.ok or not isinstance(res.raw_data, dict):
            return res

        rows = res.raw_data.get("organic_results") or res.raw_data.get("organic_data") or []
        items: list[dict[str, Any]] = []
        for row in rows[:limit]:
            link = (row.get("link") or row.get("url") or "").strip()
            title = (row.get("title") or "").strip()
            if not link or not title:
                continue
            snippet = (row.get("snippet") or "").strip()
            source_name = (row.get("source") or row.get("displayed_link") or _domain_from_url(link)).strip()
            items.append(
                {
                    "title": title,
                    "description": snippet,
                    "source_url": link,
                    "canonical_url": canonicalize_url(link),
                    "source_name": source_name[:200],
                    "published_date": str(row.get("date") or ""),
                    "raw_response_ref": json.dumps({"rank": row.get("rank"), "query": query})[:500],
                }
            )
        res.items = items
        return res

    async def google_news(
        self,
        query: str,
        *,
        country: str = "in",
        language: str = "en",
        limit: int = 10,
        bypass_cache: bool = False,
    ) -> ScrapingdogResult:
        """Call documented Google News API (v2): GET https://api.scrapingdog.com/google_news/v2."""
        params: dict[str, Any] = {
            "query": query,
            "country": country or "in",
            "language": language or "en",
        }
        res = await self._request(
            "google_news",
            "/google_news/v2",
            params,
            ttl=900,
            credits_cost=CREDIT_COSTS["google_news"],
            expect_json=True,
            bypass_cache=bypass_cache,
        )
        if not res.ok or not isinstance(res.raw_data, dict):
            return res

        rows = res.raw_data.get("news_results") or res.raw_data.get("results") or []
        items: list[dict[str, Any]] = []
        for row in rows[:limit]:
            link = (row.get("link") or row.get("url") or "").strip()
            title = (row.get("title") or "").strip()
            if not link or not title:
                continue
            authors = row.get("authors") or []
            author_str = ", ".join(str(a) for a in authors) if isinstance(authors, list) else str(authors or "")
            raw_source = row.get("source")
            if isinstance(raw_source, dict):
                source_str = str(raw_source.get("name") or raw_source.get("title") or "")
            else:
                source_str = str(raw_source or "")
            source_name = (source_str.strip() or _domain_from_url(link))[:200]
            items.append(
                {
                    "title": title,
                    "description": (row.get("snippet") or "").strip(),
                    "source_url": link,
                    "canonical_url": canonicalize_url(link),
                    "source_name": source_name,
                    "author": author_str[:200],
                    "image_url": (row.get("thumbnail") or row.get("imgSrc") or "")[:1000],
                    "published_date": str(row.get("date") or row.get("lastUpdated") or "")[:100],
                    "raw_response_ref": json.dumps({"rank": row.get("rank"), "query": query})[:500],
                }
            )
        res.items = items
        return res

    async def google_jobs(
        self,
        query: str,
        *,
        country: str = "in",
        domain: str = "google.co.in",
        language: str = "en",
        ltype: str = "",
        next_page_token: str = "",
        limit: int = 10,
        bypass_cache: bool = False,
    ) -> ScrapingdogResult:
        """Call documented Google Jobs API: GET https://api.scrapingdog.com/google_jobs."""
        params: dict[str, Any] = {
            "query": query,
            "country": country or "in",
            "domain": domain or "google.co.in",
            "language": language or "en",
        }
        if ltype:
            params["ltype"] = ltype
        if next_page_token:
            params["next_page_token"] = next_page_token

        res = await self._request(
            "google_jobs",
            "/google_jobs",
            params,
            ttl=1800,
            credits_cost=CREDIT_COSTS["google_jobs"],
            expect_json=True,
            bypass_cache=bypass_cache,
        )
        if not res.ok or not isinstance(res.raw_data, dict):
            return res

        rows = res.raw_data.get("jobs_results") or []
        items: list[dict[str, Any]] = []
        for row in rows[:limit]:
            title = (row.get("title") or "").strip()
            if not title:
                continue
            company = (row.get("company_name") or "").strip()
            location = (row.get("location") or "").strip()
            via = (row.get("via") or "").strip()
            extensions = row.get("extensions") or []
            detected = row.get("detected_extensions") or {}
            apply_list = row.get("apply_links") or row.get("apply_options") or []
            apply_url = ""
            if isinstance(apply_list, list) and apply_list:
                apply_url = (apply_list[0].get("link") or "").strip()
            share_link = (row.get("share_link") or "").strip()
            job_id = (row.get("job_id") or "").strip()
            source_url = apply_url or share_link or (f"https://www.google.com/search?ibp=htl;jobs&q={query}#job={job_id[:24]}" if job_id else "")
            if not source_url:
                continue

            posted_at = str(detected.get("posted_at") or "")
            schedule_type = str(detected.get("schedule_type") or "")
            if not schedule_type and isinstance(extensions, list):
                for ext in extensions:
                    if any(k in str(ext).lower() for k in ("full-time", "part-time", "intern", "contract")):
                        schedule_type = str(ext)
                        break
            if not posted_at and isinstance(extensions, list):
                for ext in extensions:
                    if any(k in str(ext).lower() for k in ("ago", "hour", "day", "week")):
                        posted_at = str(ext)
                        break

            desc = (row.get("description") or "").strip()
            highlights = row.get("job_highlights") or []
            if isinstance(highlights, list) and highlights:
                hl_parts = []
                for hl in highlights[:3]:
                    if isinstance(hl, dict):
                        hl_title = (hl.get("title") or "").strip()
                        hl_items = [str(x).strip() for x in (hl.get("items") or [])[:4] if str(x).strip()]
                        if hl_items:
                            hl_parts.append(f"{hl_title + ': ' if hl_title else ''}{'; '.join(hl_items)}")
                if hl_parts:
                    hl_text = " | ".join(hl_parts)
                    desc = f"{desc}\n{hl_text}".strip() if desc else hl_text
            if not desc and isinstance(extensions, list):
                desc = " | ".join(str(x) for x in extensions)

            # Canonical URL uses apply_url or job_id fallback so distinct jobs at same provider aren't collapsed
            canon = canonicalize_url(apply_url or share_link) if (apply_url or share_link) else f"google_jobs://{job_id or title}"
            items.append(
                {
                    "title": title,
                    "description": desc[:1500],
                    "company_name": company[:200],
                    "location": location[:200],
                    "job_type": schedule_type[:80],
                    "apply_url": (apply_url or share_link)[:1000],
                    "source_url": source_url[:1000],
                    "canonical_url": canon[:1000],
                    "source_name": (via or company or "Google Jobs")[:200],
                    "published_date": posted_at[:100],
                    "raw_response_ref": json.dumps({"job_id": job_id[:80], "query": query})[:500],
                }
            )
        res.items = items
        return res

    async def scrape_webpage(
        self,
        url: str,
        *,
        dynamic: bool = False,
        wait: int = 0,
        formats: str = "",
        extra_allowed_domains: list[str] | None = None,
        enforce_allowlist: bool = True,
        bypass_cache: bool = False,
    ) -> ScrapingdogResult:
        """Call documented Web Scraping API: GET https://api.scrapingdog.com/scrape."""
        endpoint = f"{BASE_URL}/scrape"
        safe, reason = is_public_safe_url(url)
        if not safe:
            return ScrapingdogResult(ok=False, api_type="web_scrape", endpoint=endpoint, error=reason)

        if enforce_allowlist and not is_allowed_domain(url, extra_allowed_domains=extra_allowed_domains):
            return ScrapingdogResult(
                ok=False,
                api_type="web_scrape",
                endpoint=endpoint,
                error="URL domain is not in SCRAPE_ALLOWED_DOMAINS or the configured official college website.",
            )

        params: dict[str, Any] = {"url": url}
        if dynamic:
            params["dynamic"] = "true"
            if wait and 0 < int(wait) <= 35000:
                params["wait"] = str(int(wait))
        if formats:
            params["formats"] = formats

        cost = CREDIT_COSTS["web_scrape_dynamic"] if dynamic else CREDIT_COSTS["web_scrape"]
        res = await self._request(
            "web_scrape",
            "/scrape",
            params,
            credits_cost=cost,
            expect_json=False,
            bypass_cache=bypass_cache,
        )
        if not res.ok:
            return res

        raw_html = res.raw_data if isinstance(res.raw_data, str) else json.dumps(res.raw_data)
        extracted = self.extract_college_page_items(url, raw_html)
        res.items = extracted
        return res

    @staticmethod
    def extract_college_page_items(base_url: str, html: str, max_items: int = 15) -> list[dict[str, Any]]:
        """Parse public college HTML into structured notice/event/calendar/faculty records."""
        if not html:
            return []
        try:
            soup = BeautifulSoup(html, "html.parser")
            for tag in soup(["script", "style", "noscript", "svg"]):
                tag.decompose()
            page_title = (soup.title.get_text(" ", strip=True) if soup.title else "") or _domain_from_url(base_url)

            candidates: list[dict[str, Any]] = []
            seen_titles: set[str] = set()
            seen_urls: set[str] = set()
            keywords = (
                "notice",
                "circular",
                "announcement",
                "exam",
                "timetable",
                "calendar",
                "event",
                "workshop",
                "seminar",
                "hackathon",
                "placement",
                "internship",
                "admission",
                "faculty",
                "department",
                "schedule",
                "result",
            )

            for a in soup.find_all("a", href=True):
                text = re.sub(r"\s+", " ", a.get_text(" ", strip=True))
                if len(text) < 8 or len(text) > 220:
                    continue
                href = a["href"].strip()
                if href.startswith(("#", "javascript:", "mailto:", "tel:")):
                    continue
                full_url = urljoin(base_url, href)
                low = f"{text} {href}".lower()
                if not any(k in low for k in keywords):
                    continue
                t_key = text.lower()
                canon_u = canonicalize_url(full_url)
                if t_key in seen_titles or canon_u in seen_urls:
                    continue
                seen_titles.add(t_key)
                seen_urls.add(canon_u)

                parent_text = ""
                if a.parent:
                    parent_text = re.sub(r"\s+", " ", a.parent.get_text(" ", strip=True))[:400]

                candidates.append(
                    {
                        "title": text[:280],
                        "description": parent_text or f"Discovered on {page_title}",
                        "source_url": full_url[:1000],
                        "canonical_url": canon_u,
                        "source_name": _domain_from_url(base_url) or page_title[:120],
                        "published_date": "",
                        "raw_response_ref": json.dumps({"page_url": base_url, "page_title": page_title[:120]})[:500],
                    }
                )
                if len(candidates) >= max_items:
                    break

            if len(candidates) < max_items:
                for row in soup.find_all(["tr", "li", "article"]):
                    row_text = re.sub(r"\s+", " ", row.get_text(" ", strip=True))
                    if len(row_text) < 20 or len(row_text) > 500:
                        continue
                    if not any(k in row_text.lower() for k in keywords):
                        continue
                    row_title = row_text[:120]
                    t_key = row_title.lower()
                    if t_key in seen_titles:
                        continue
                    first_a = row.find("a", href=True)
                    if first_a and not first_a["href"].strip().startswith(("#", "javascript:", "mailto:", "tel:")):
                        row_url = urljoin(base_url, first_a["href"].strip())
                        canon_u = canonicalize_url(row_url)
                    else:
                        frag = hashlib.sha1(t_key.encode("utf-8")).hexdigest()[:8]
                        row_url = f"{base_url.split('#', 1)[0]}#item-{frag}"
                        canon_u = f"{canonicalize_url(base_url)}#item-{frag}"
                    if canon_u in seen_urls:
                        continue
                    seen_titles.add(t_key)
                    seen_urls.add(canon_u)
                    candidates.append(
                        {
                            "title": row_title[:280],
                            "description": row_text[:450],
                            "source_url": row_url[:1000],
                            "canonical_url": canon_u[:1000],
                            "source_name": _domain_from_url(base_url) or page_title[:120],
                            "published_date": "",
                            "raw_response_ref": json.dumps({"page_url": base_url, "page_title": page_title[:120]})[:500],
                        }
                    )
                    if len(candidates) >= max_items:
                        break

            if not candidates:
                body_text = re.sub(r"\s+", " ", soup.get_text(" ", strip=True))[:1200]
                if body_text:
                    candidates.append(
                        {
                            "title": page_title[:280],
                            "description": body_text,
                            "source_url": base_url[:1000],
                            "canonical_url": canonicalize_url(base_url),
                            "source_name": _domain_from_url(base_url),
                            "published_date": "",
                            "raw_response_ref": json.dumps({"page_url": base_url})[:500],
                        }
                    )
            return candidates
        except Exception:
            text = _strip_html_fallback(html, max_chars=1200)
            if not text:
                return []
            return [
                {
                    "title": _domain_from_url(base_url) or "Scraped webpage",
                    "description": text,
                    "source_url": base_url[:1000],
                    "canonical_url": canonicalize_url(base_url),
                    "source_name": _domain_from_url(base_url),
                    "published_date": "",
                    "raw_response_ref": json.dumps({"page_url": base_url})[:500],
                }
            ]


scrapingdog_service = ScrapingdogService()
