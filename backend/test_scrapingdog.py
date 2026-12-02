"""Comprehensive integration tests for Scrapingdog APIs, pipeline, deduplication, admin verification & AI retrieval."""

import os
import tempfile
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/scraping_test.db"
os.environ["SCRAPINGDOG_SCHEDULER_ENABLED"] = "false"
os.environ["SCRAPINGDOG_API_KEY"] = ""

from app.main import app  # noqa: E402
from app.config import settings  # noqa: E402
from app.services import gemini  # noqa: E402
from app.services.scrapingdog_service import (  # noqa: E402
    canonicalize_url,
    content_fingerprint,
    scrapingdog_service,
)


def _mock_transport_factory():
    """Simulate Scrapingdog documented JSON/HTML responses for all 5 endpoints."""

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        params = dict(request.url.params)
        assert params.get("api_key") == "test-key-123", f"Missing api_key in {request.url}"

        if path == "/account":
            return httpx.Response(
                200,
                json={
                    "threadCount": 2,
                    "requestLimit": 1000,
                    "requestUsed": 120,
                    "validity": 28,
                    "concurrency_limit": 5,
                    "pack": "lite",
                    "pack_type": "monthly",
                },
            )
        if path == "/google":
            q = params.get("query", "")
            if "hackathon" in q.lower():
                return httpx.Response(
                    200,
                    json={
                        "organic_results": [
                            {
                                "title": "Smart Campus National Hackathon 2026",
                                "link": "https://example.edu.in/events/hackathon-2026?utm_source=google",
                                "snippet": "Annual 36-hour coding hackathon for MCA and BCA students.",
                                "source": "example.edu.in",
                                "date": "2026-12-10",
                                "rank": 1,
                            },
                            {
                                "title": "AI Workshop on Python & LangChain",
                                "link": "https://example.edu.in/events/python-workshop",
                                "snippet": "Hands-on workshop on building AI assistants.",
                                "source": "example.edu.in",
                                "rank": 2,
                            },
                        ]
                    },
                )
            return httpx.Response(
                200,
                json={
                    "organic_results": [
                        {
                            "title": "Semester Examination Notice Dec 2026",
                            "link": "https://example.edu.in/notices/exam-dec-2026",
                            "snippet": "Official examination timetable and guidelines.",
                            "source": "example.edu.in",
                            "rank": 1,
                        }
                    ]
                },
            )
        if path == "/google_news/v2":
            return httpx.Response(
                200,
                json={
                    "news_results": [
                        {
                            "title": "Campus Placement Drive Records 90% Offers",
                            "link": "https://news.example.com/campus-placement-2026",
                            "source": {"name": "Campus Chronicle"},
                            "date": "2026-11-28T10:00:00.000Z",
                            "snippet": "Tech companies recruit Python and Java graduates.",
                            "rank": 1,
                        }
                    ]
                },
            )
        if path == "/google_jobs":
            return httpx.Response(
                200,
                json={
                    "jobs_results": [
                        {
                            "title": "Python Developer Intern",
                            "company_name": "TechNova Labs",
                            "location": "Bengaluru, India",
                            "via": "via LinkedIn",
                            "description": "Internship for MCA/BCA students skilled in Python, FastAPI, and AI/ML.",
                            "job_highlights": [
                                {"title": "Qualifications", "items": ["Pursuing MCA or BCA", "Python & FastAPI"]}
                            ],
                            "detected_extensions": {
                                "posted_at": "1 day ago",
                                "schedule_type": "Internship",
                            },
                            "apply_links": [
                                {"title": "Apply on LinkedIn", "link": "https://linkedin.com/jobs/view/998877"}
                            ],
                            "job_id": "job-py-intern-1",
                        },
                        {
                            "title": "Junior Java Placement Trainee",
                            "company_name": "CloudAxis Systems",
                            "location": "Pune, India",
                            "via": "via Naukri",
                            "extensions": ["2 days ago", "Full-time"],
                            "apply_links": [
                                {"title": "Apply on Naukri", "link": "https://naukri.com/job/554433"}
                            ],
                            "job_id": "job-java-1",
                        },
                    ]
                },
            )
        if path == "/scrape":
            assert params.get("url") == "https://example.edu.in"
            if params.get("dynamic") == "true":
                assert params.get("wait") == "3000"
            else:
                assert "dynamic" not in params
                assert "wait" not in params
            html = """
            <html><head><title>Example Institute of Technology</title></head>
            <body>
              <h1>Latest Announcements</h1>
              <ul>
                <li><a href="/notices/academic-calendar-2027">Academic Calendar 2026-27 Released</a></li>
                <li><a href="/events/ai-seminar">Department AI/ML Seminar Schedule</a></li>
              </ul>
              <table>
                <tr><td>Computer Science Department Faculty Directory: Dr. R. Verma (HOD)</td></tr>
              </table>
            </body></html>
            """
            return httpx.Response(200, text=html)
        return httpx.Response(404, text="Not found")

    return httpx.MockTransport(handler)


def run_tests():
    # 1. URL canonicalization & fingerprint unit checks
    assert canonicalize_url("https://www.Example.EDU/events/hack/?utm_source=x&a=1#top") == "https://example.edu/events/hack?a=1"
    fp1 = content_fingerprint("Hackathon 2026", "https://example.edu/h?utm_medium=social", "Build apps")
    fp2 = content_fingerprint("  hackathon 2026 ", "https://www.example.edu/h/", "Build apps")
    assert fp1 == fp2

    captured = {}

    def fake_gemini(question, college_ctx, web_ctx, history, lang):
        captured["question"] = question
        captured["college_ctx"] = college_ctx
        captured["web_ctx"] = web_ctx
        return "Mock AI reply based on verified context."

    gemini.answer = fake_gemini

    with TestClient(app) as client:
        # Auth setup
        st_res = client.post("/api/auth/register", json={"name": "Riya", "email": "riya@campus.edu", "password": "password123"})
        assert st_res.status_code == 201, st_res.text
        st_hdr = {"Authorization": f"Bearer {st_res.json()['token']}"}

        ad_res = client.post("/api/auth/admin/login", json={"email": "admin@campus.edu", "password": "Admin@12345"})
        assert ad_res.status_code == 200, ad_res.text
        ad_hdr = {"Authorization": f"Bearer {ad_res.json()['token']}"}

        # Student forbidden on admin scraping endpoints
        assert client.get("/api/admin/scraping/status", headers=st_hdr).status_code == 403

        # Without API key -> honest unconfigured status (no fabricated credits)
        st_unconf = client.get("/api/admin/scraping/status", headers=ad_hdr).json()
        assert st_unconf["connection"]["configured"] is False
        assert st_unconf["account"] is None

        # Configure college dynamically
        cfg_res = client.put(
            "/api/admin/scraping/config",
            headers=ad_hdr,
            json={
                "college_name": "Example Institute of Technology",
                "official_website": "https://example.edu.in",
                "departments": "MCA, BCA, CSE",
                "search_keywords": "Python, Java, AI/ML, Hackathon, Workshop",
                "country": "in",
                "google_domain": "google.co.in",
                "scraping_interval_minutes": 180,
                "max_credits_per_run": 50,
                "daily_credit_limit": 200,
                "auto_scrape_enabled": True,
            },
        )
        assert cfg_res.status_code == 200, cfg_res.text
        sources = client.get("/api/admin/scraping/sources", headers=ad_hdr).json()
        assert any("Example Institute of Technology hackathon" in s["query_or_url"] for s in sources)
        assert any(s["source_type"] == "web_scrape" and s["query_or_url"] == "https://example.edu.in" for s in sources)

        # Now patch SCRAPINGDOG_API_KEY + httpx.AsyncClient transport to test all 5 APIs separately
        orig_async_client = httpx.AsyncClient
        mock_transport = _mock_transport_factory()

        def patched_client(*args, **kwargs):
            kwargs["transport"] = mock_transport
            return orig_async_client(*args, **kwargs)

        with patch.object(settings, "SCRAPINGDOG_API_KEY", "test-key-123"), patch(
            "app.services.scrapingdog_service.httpx.AsyncClient", side_effect=patched_client
        ):
            scrapingdog_service.clear_cache()
            scrapingdog_service.reset_backoff()

            # Test each API separately
            for api_type, body in [
                ("account", {}),
                ("google_search", {"query_or_url": "Example Institute of Technology hackathon"}),
                ("google_news", {"query_or_url": "Example Institute of Technology"}),
                ("google_jobs", {"query_or_url": "Python Developer Internship"}),
                ("web_scrape", {"query_or_url": "https://example.edu.in"}),
                ("web_scrape", {"query_or_url": "https://example.edu.in", "dynamic": True, "wait": 3000}),
            ]:
                tr = client.post(f"/api/admin/scraping/test/{api_type}", headers=ad_hdr, json=body)
                assert tr.status_code == 200, f"{api_type} failed: {tr.text}"
                data = tr.json()
                assert data["ok"] is True, f"{api_type} error: {data}"
                assert data["items_count"] >= 1, f"{api_type} returned 0 items"
                assert "test-key-123" not in tr.text  # never expose API key

            # Check live Account API credits in /status
            status_ok = client.get("/api/admin/scraping/status", headers=ad_hdr).json()
            assert status_ok["account"]["remaining_credits"] == 880
            assert status_ok["account"]["pack"] == "lite"

            # Run automated pipeline twice (ensures rotation + cache/dedupe leaves 0 new dupes)
            run1 = client.post("/api/admin/scraping/run", headers=ad_hdr, json={"background": False}).json()
            assert run1["status"] == "completed"
            assert run1["items_saved"] >= 5, run1

            run2 = client.post("/api/admin/scraping/run", headers=ad_hdr, json={"background": False}).json()
            assert run2["status"] == "completed"
            run3 = client.post("/api/admin/scraping/run", headers=ad_hdr, json={"background": False}).json()
            assert run3["items_saved"] == 0, run3

        # Verify pending items are NOT exposed to students or AI chatbot before admin approval
        assert client.get("/api/discover/events", headers=st_hdr).json() == []
        assert client.get("/api/discover/jobs", headers=st_hdr).json() == []
        assert client.get("/api/discover/notices", headers=st_hdr).json() == []
        assert client.get("/api/discover/news", headers=st_hdr).json() == []

        # Admin approves discovered items across events, jobs, news, notices
        for kind in ("events", "jobs", "news", "notices"):
            pending = client.get(f"/api/admin/scraping/items?kind={kind}&status=pending", headers=ad_hdr).json()
            assert len(pending) >= 1, f"Expected pending items for {kind}"
            for item in pending:
                vr = client.post(
                    f"/api/admin/scraping/items/{kind}/{item['id']}/verify",
                    headers=ad_hdr,
                    json={"status": "approved"},
                )
                assert vr.status_code == 200
                assert vr.json()["verification_status"] == "approved"

        # Student notifications created on approval (and re-approving does not duplicate notifications)
        notifs = client.get("/api/discover/notifications", headers=st_hdr).json()
        notif_count = len(notifs["items"])
        assert notifs["unread_count"] >= 4
        first_event = client.get("/api/admin/scraping/items?kind=events&status=approved", headers=ad_hdr).json()[0]
        client.post(f"/api/admin/scraping/items/events/{first_event['id']}/verify", headers=ad_hdr, json={"status": "rejected"})
        client.post(f"/api/admin/scraping/items/events/{first_event['id']}/verify", headers=ad_hdr, json={"status": "approved"})
        assert len(client.get("/api/discover/notifications", headers=st_hdr).json()["items"]) == notif_count

        assert client.post("/api/discover/notifications/read", headers=st_hdr, json={}).status_code == 200
        assert client.get("/api/discover/notifications", headers=st_hdr).json()["unread_count"] == 0

        # Student /discover endpoints now return approved items
        assert len(client.get("/api/discover/events", headers=st_hdr).json()) >= 1
        assert len(client.get("/api/discover/jobs?q=Python", headers=st_hdr).json()) >= 1

        # AI Campus Assistant retrieves verified PostgreSQL records + source URLs for all 5 target queries
        for query, expected_substr in [
            ("Find upcoming college hackathons.", "Smart Campus National Hackathon 2026"),
            ("Show recent placement opportunities.", "Placement"),
            ("Find internships for Python developers.", "Python Developer Intern"),
            ("What are the latest college announcements?", "Academic Calendar"),
            ("Show upcoming workshops.", "AI Workshop on Python"),
        ]:
            chat_r = client.post("/api/chat", headers=st_hdr, json={"message": query, "language": "en"})
            assert chat_r.status_code == 200, chat_r.text
            body = chat_r.json()
            assert expected_substr in captured["college_ctx"], f"Missing '{expected_substr}' for '{query}': {captured['college_ctx']}"
            assert any(s.get("url") for s in body["sources"]), f"Expected source URL in {body['sources']}"

        # Logs check
        logs = client.get("/api/admin/scraping/logs", headers=ad_hdr).json()
        assert len(logs) >= 5

    print("ALL SCRAPINGDOG INTEGRATION TESTS PASSED")


if __name__ == "__main__":
    run_tests()
