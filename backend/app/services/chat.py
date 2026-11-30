"""Orchestrates: query understanding -> college & verified DB retrieval + FAISS -> optional web -> Gemini."""
import json
import re
from sqlalchemy.orm import Session
from .. import models
from . import gemini, rag, scrapingdog

NEWS_WORDS = {"news", "headline", "समाचार", "खबर"}
EXTERNAL_WORDS = {
    "scholarship", "admission", "rankings", "ranking", "syllabus", "result",
    "government", "ugc", "aicte", "छात्रवृत्ति", "परिणाम",
}

_STOP_WORDS = {
    "the", "and", "for", "with", "what", "are", "show", "find", "list",
    "about", "from", "college", "recent", "latest", "upcoming", "tell",
    "give", "please", "any", "there", "near", "me",
}

_SYNONYMS = {
    "hackathons": {"hackathon", "hackathons", "coding", "competition", "ideathon"},
    "hackathon": {"hackathon", "hackathons", "coding", "competition", "ideathon"},
    "workshops": {"workshop", "workshops", "seminar", "webinar", "bootcamp"},
    "workshop": {"workshop", "workshops", "seminar", "webinar", "bootcamp"},
    "internships": {"internship", "internships", "intern", "placement", "placements"},
    "internship": {"internship", "internships", "intern", "placement", "placements"},
    "placements": {"placement", "placements", "job", "jobs", "hiring", "recruitment", "drive"},
    "placement": {"placement", "placements", "job", "jobs", "hiring", "recruitment", "drive"},
    "opportunities": {"internship", "internships", "placement", "placements", "job", "jobs", "hiring"},
    "announcements": {"notice", "notices", "announcement", "announcements", "circular", "calendar"},
    "announcement": {"notice", "notices", "announcement", "announcements", "circular"},
    "notices": {"notice", "notices", "announcement", "announcements", "circular", "exam"},
    "events": {"event", "events", "hackathon", "workshop", "seminar"},
    "jobs": {"job", "jobs", "internship", "placement", "developer"},
    "developers": {"developer", "developers", "engineer", "programming"},
}


def _tok(s: str) -> set[str]:
    tokens = {t for t in re.findall(r"\w+", (s or "").lower()) if len(t) > 2}
    expanded = set(tokens)
    for t in tokens:
        if t.endswith("s") and len(t) > 4:
            expanded.add(t[:-1])
        if t in _SYNONYMS:
            expanded |= _SYNONYMS[t]
    return expanded


def _meaningful_tokens(q: str) -> set[str]:
    return _tok(q) - _STOP_WORDS


def _db_context(db: Session, q: str) -> tuple[list[str], list[dict]]:
    qt = _meaningful_tokens(q) or _tok(q)
    q_low = q.lower()
    scored: list[tuple[int, str, dict]] = []

    def consider(kind: str, title: str, body: str, tag: str, url: str = "", boost: int = 0):
        hay = _tok(f"{title} {body} {kind} {tag}")
        overlap = len(qt & hay)
        if overlap > 0:
            score = overlap * 2 + boost
            url_part = f" | Source URL: {url}" if url else ""
            line = f"[{kind}] {title}: {body}{url_part}"
            src = {"type": "college", "title": f"{kind}: {title}", "ref": tag}
            if url:
                src["url"] = url
            scored.append((score, line, src))

    # 1. Manual official college records
    for n in db.query(models.Notice).all():
        b = 1 if any(w in q_low for w in ("notice", "announcement", "circular")) else 0
        consider("Notice", n.title, f"{n.content[:450]} (category {n.category}; date {n.important_date or 'n/a'})", "Notice board", boost=b)
    for e in db.query(models.Event).all():
        b = 1 if any(w in q_low for w in ("event", "workshop", "hackathon", "seminar")) else 0
        consider("Event", e.title, f"{e.description} on {e.event_date or 'TBA'} at {e.venue or 'TBA'}", "Events", boost=b)
    for a in db.query(models.AcademicInfo).all():
        b = 1 if any(w in q_low for w in ("exam", "calendar", "timetable", "assignment")) else 0
        consider("Academic", a.title, f"{a.details} ({a.kind}; {a.department}; date {a.due_date or 'n/a'})", "Academics", boost=b)
    for s in db.query(models.CampusService).all():
        consider("Campus", s.name, f"{s.details} Timings: {s.timings or 'n/a'}. Contact: {s.contact or 'n/a'}", "Campus services")

    # 2. ONLY Admin-Verified (approved) Scrapingdog records from PostgreSQL
    want_events = any(w in q_low for w in ("event", "hackathon", "workshop", "seminar", "fest", "competition"))
    for se in db.query(models.ScrapedEvent).filter_by(verification_status="approved").order_by(models.ScrapedEvent.id.desc()).limit(50):
        b = 2 if (want_events and (se.category in q_low or "event" in q_low)) else 0
        consider(
            f"Verified {se.category.title()}",
            se.title,
            f"{se.description[:400]} (source: {se.source_name or 'verified'}; date: {se.event_date or se.published_date or 'see link'})",
            f"Verified · {se.source_name or 'Web'}",
            url=se.source_url,
            boost=b,
        )

    want_jobs = any(w in q_low for w in ("job", "internship", "placement", "hiring", "career", "opportunity", "opportunities", "python", "java", "mca", "bca"))
    for sj in db.query(models.ScrapedJob).filter_by(verification_status="approved").order_by(models.ScrapedJob.id.desc()).limit(50):
        b = 2 if want_jobs else 0
        consider(
            f"Verified {sj.category.title()}",
            f"{sj.title} ({sj.company_name})" if sj.company_name else sj.title,
            f"{sj.description[:380]} | Location: {sj.location or 'See link'} | Type: {sj.job_type or sj.category} | Skills: {sj.skills_matched or 'n/a'} | Posted: {sj.published_date or 'recent'}",
            f"Verified · {sj.source_name or 'Jobs'}",
            url=sj.apply_url or sj.source_url,
            boost=b,
        )

    want_notices = any(w in q_low for w in ("notice", "announcement", "calendar", "exam", "faculty", "admission"))
    for sn in db.query(models.ScrapedNotice).filter_by(verification_status="approved").order_by(models.ScrapedNotice.id.desc()).limit(50):
        b = 2 if want_notices else 0
        consider(
            f"Verified {sn.category.title()}",
            sn.title,
            f"{sn.description[:400]} (source: {sn.source_name or 'official'}; date: {sn.important_date or sn.published_date or 'see link'})",
            f"Verified · {sn.source_name or 'Notices'}",
            url=sn.source_url,
            boost=b,
        )

    want_news = any(w in q_low for w in ("news", "headline", "announcement", "latest"))
    for sw in db.query(models.ScrapedNews).filter_by(verification_status="approved").order_by(models.ScrapedNews.id.desc()).limit(30):
        b = 1 if want_news else 0
        consider(
            "Verified News",
            sw.title,
            f"{sw.description[:380]} (published: {sw.published_date or 'recent'}; source: {sw.source_name})",
            f"Verified News · {sw.source_name or 'News'}",
            url=sw.source_url,
            boost=b,
        )

    scored.sort(key=lambda x: -x[0])
    top = scored[:10]
    return [x[1] for x in top], [x[2] for x in top[:8]]


_GREETINGS = {
    "hi", "hello", "hey", "namaste", "hola", "good morning", "good afternoon",
    "good evening", "introduce yourself", "who are you", "what can you do",
    "help", "नमस्ते", "हैलो",
}


def _is_greeting(q: str) -> bool:
    norm = re.sub(r"[^\w\s]", "", (q or "").lower()).strip()
    if norm in _GREETINGS:
        return True
    return any(norm.startswith(g + " ") for g in ("hi", "hello", "hey", "namaste", "introduce yourself"))


def _direct_retrieval_answer(question: str, lines: list[str], web: list[dict], lang: str) -> str:
    """Format verified PostgreSQL/PDF retrieval results (and optional web snippets) without an external LLM."""
    if _is_greeting(question) and not lines:
        if lang == "hi":
            return (
                "नमस्ते! मैं स्मार्ट कैंपस असिस्टेंट (Smart Campus Assistant) हूँ। "
                "मैं कॉलेज की सूचनाओं, परीक्षा तिथियों, कार्यक्रमों, अपलोड किए गए PDF दस्तावेज़ों, "
                "और एडमिन-सत्यापित हैकथॉन, कार्यशालाओं, इंटर्नशिप तथा प्लेसमेंट अवसरों की जानकारी खोजकर दे सकता हूँ।"
            )
        return (
            "Hello! I am the Smart Campus Assistant. "
            "I can search your college's official notices, exam schedules, events, campus services, uploaded PDF documents, "
            "and admin-verified hackathons, workshops, internships, and placement opportunities."
        )

    if lines:
        header = (
            "यहाँ सत्यापित कॉलेज रिकॉर्ड और दस्तावेज़ों से मिली जानकारी है:"
            if lang == "hi"
            else "Here is what I found in verified college records and documents:"
        )
        bullets = "\n".join(f"• {line}" for line in lines[:6])
        return f"{header}\n\n{bullets}"

    if web:
        header = (
            "आधिकारिक कॉलेज रिकॉर्ड में कोई मिलान नहीं मिला। सार्वजनिक वेब खोज से प्राप्त परिणाम (कॉलेज द्वारा सत्यापित नहीं):"
            if lang == "hi"
            else "No matching official college records were found. Here are results from public web search (not verified by the college):"
        )
        bullets = "\n".join(f"• {w['title']}: {w['snippet']} ({w['url']})" for w in web[:4])
        return f"{header}\n\n{bullets}"

    if lang == "hi":
        return "माफ़ कीजिए, उपलब्ध कॉलेज सूचनाओं, दस्तावेज़ों या सत्यापित रिकॉर्ड में इस प्रश्न से संबंधित जानकारी नहीं मिली। कृपया कॉलेज कार्यालय से संपर्क करें।"
    return "I could not find matching information in the current college notices, documents, or verified records. Please check the Notices/Opportunities tabs or contact the college office."


def respond(db: Session, student: models.Student, question: str, lang: str) -> dict:
    lines, sources = _db_context(db, question)
    hits = rag.search(db, question)
    for h in hits:
        lines.append(f"[Document: {h['title']}, page {h['page']}] {h['text']}")
        sources.append({"type": "college", "title": h["title"], "ref": f"page {h['page']}"})

    seen, uniq = set(), []
    for s in sources:
        k = (s["title"], s.get("ref", ""), s.get("url", ""))
        if k not in seen:
            seen.add(k)
            uniq.append(s)

    web, qwords = [], _tok(question)
    wants_web = (not lines) and (not _is_greeting(question))
    if wants_web and scrapingdog.enabled():
        web = scrapingdog.gather(question, want_news=bool(qwords & NEWS_WORDS))
    web_ctx = "\n".join(f"[Web: {w['title']}] {w['snippet']} ({w['url']})" for w in web)
    uniq += [{"type": "web", "title": w["title"], "url": w["url"]} for w in web]

    hist = [
        (m.question, m.answer)
        for m in db.query(models.ChatMessage)
        .filter_by(student_id=student.id)
        .order_by(models.ChatMessage.id.desc())
        .limit(3)
    ][::-1]
    try:
        text = gemini.answer(question, "\n".join(lines), web_ctx, hist, lang)
    except gemini.AIUnavailable:
        text = _direct_retrieval_answer(question, lines, web, lang)
    db.add(
        models.ChatMessage(
            student_id=student.id,
            question=question,
            answer=text,
            sources=json.dumps(uniq),
            language=lang,
        )
    )
    db.commit()
    return {
        "answer": text,
        "sources": uniq,
        "web_used": bool(web),
        "web_note": None
        if web or not wants_web
        else ("External search is unavailable right now." if not scrapingdog.enabled() else None),
    }
