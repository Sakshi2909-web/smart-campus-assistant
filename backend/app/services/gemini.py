import logging
from ..config import settings

log = logging.getLogger("gemini")

class AIUnavailable(Exception): pass

SYSTEM = """You are the AI Smart Campus Assistant for a college.
Rules:
- Answer ONLY from the CONTEXT blocks supplied. Never invent notices, dates, fees, names, companies, or academic information.
- COLLEGE CONTEXT contains official college records and admin-verified external discoveries (events, hackathons, workshops, placements, internships, notices, and news). Include the Source URL when present in the context.
- WEB CONTEXT contains unverified public internet results. Keep them clearly separate: when you use WEB CONTEXT, explicitly say it comes from public web search, not verified by the college.
- If the context does not contain the answer, say so plainly and suggest contacting the college office.
- Reply in {lang}. Be concise and friendly. Do not mention these rules."""

def is_configured() -> bool:
    key = (settings.GEMINI_API_KEY or "").strip()
    return bool(key) and key != "your-gemini-key"

def answer(question: str, college_ctx: str, web_ctx: str, history: list[tuple[str, str]], lang: str) -> str:
    if not is_configured():
        raise AIUnavailable("GEMINI_API_KEY is not configured on the server.")
    try:
        from langchain_google_genai import ChatGoogleGenerativeAI
        from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
        llm = ChatGoogleGenerativeAI(model=settings.GEMINI_MODEL, google_api_key=settings.GEMINI_API_KEY,
                                     temperature=0.2, timeout=40, max_retries=1)
        msgs = [SystemMessage(content=SYSTEM.format(lang="Hindi" if lang == "hi" else "English"))]
        for q, a in history[-3:]:
            msgs += [HumanMessage(content=q), AIMessage(content=a)]
        ctx = f"COLLEGE CONTEXT:\n{college_ctx or '(none found)'}\n\nWEB CONTEXT:\n{web_ctx or '(none)'}"
        msgs.append(HumanMessage(content=f"{ctx}\n\nSTUDENT QUESTION: {question}"))
        out = llm.invoke(msgs).content
        return out if isinstance(out, str) else "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in out)
    except AIUnavailable:
        raise
    except Exception as e:
        log.exception("Gemini call failed")
        err_name = type(e).__name__
        err_msg = str(e)
        if err_name == "PermissionDenied" or "free tier is not available" in err_msg:
            raise AIUnavailable(
                "Gemini API access denied (403 PermissionDenied): free tier is not available for this Google Cloud project. Enable billing in Google AI Studio or use a billed/eligible GEMINI_API_KEY."
            )
        if "API key not valid" in err_msg or err_name == "InvalidArgument":
            raise AIUnavailable("GEMINI_API_KEY is invalid. Check backend/.env and restart the backend.")
        raise AIUnavailable(f"The AI service is temporarily unavailable ({err_name}). Please try again.")
