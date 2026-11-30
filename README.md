# AI-Powered Smart Campus Assistant

Full-stack college assistant: React + Vite + Tailwind frontend, FastAPI + PostgreSQL (or SQLite fallback) backend, Gemini via LangChain,
RAG over uploaded PDFs (Sentence Transformers + FAISS), and Scrapingdog web discovery & extraction pipeline.

## What works in this MVP
- Student register/login (JWT) and a separate admin login; role-protected APIs
- Chatbot (English/Hindi) answering from: PDFs (FAISS) + notices/events/academics/campus data + admin-verified Scrapingdog records + optional web fallback
- Source references on every answer; college/verified sources and unverified web sources are shown separately with clickable links
- Automated Scrapingdog pipeline (APScheduler): Google Search (`/google`), Google News (`/google_news/v2`), Google Jobs (`/google_jobs`), Web Scraping (`/scrape`), and Account API (`/account`) with deduplication, credit limits, caching, and admin moderation
- Admin panel: upload PDFs, full CRUD for notices, events, academics, campus services, Scrapingdog management (college config, API testing, approve/reject queue, scraping logs, live credits), view/delete students
- Student Dashboard & Opportunities feed (`/discover`) with verified alerts/notifications, notice search + category filters, chat history, responsive blue/white UI
- Scrapingdog is safe when unconfigured: no key, no credits, or timeouts never break the app (results cached, quota back-off, credit limits)
- Seed data is labelled **SAMPLE** in the UI and in titles. Editing a sample row removes its label.

## Prerequisites
Python 3.10+, Node 18+, a Gemini API key (https://aistudio.google.com/apikey). Scrapingdog key optional.

## Run in VS Code (two terminals)

**Terminal 1: backend**
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # Windows: copy .env.example .env
# edit .env: set GEMINI_API_KEY, JWT_SECRET (and SCRAPINGDOG_API_KEY if you have one)
uvicorn app.main:app --reload --port 8000
```
API docs (Swagger): http://127.0.0.1:8000/docs

**Terminal 2: frontend**
```bash
cd frontend
npm install
npm run dev
```
Open http://localhost:5173

## Logins
- Admin: `admin@campus.edu` / `Admin@12345` (change in `.env` before first run; the admin is created on first start)
- Student: register on the site

## Try it
1. Log in as admin, open **Documents**, upload a text-based PDF (a notice, calendar), keep "publish as notice" ticked.
2. Log out, register a student, open **Assistant**, ask about the PDF content in English or Hindi.
3. Ask something not in college data: with Scrapingdog configured you get labelled web results with links; otherwise the bot says it has no information.

## Tests
```bash
cd backend && python test_smoke.py && python test_scrapingdog.py
```
Covers register/login, role checks, notice CRUD/search, PDF upload+processing, retrieval into the chatbot, Hindi flag,
Scrapingdog-off behaviour, Scrapingdog APIs (`/account`, `/google`, `/google_news/v2`, `/google_jobs`, `/scrape`), duplicate detection, admin verification, notifications, and chat history (Gemini and external Scrapingdog HTTP are mocked in automated tests).

## Notes and limits
- First chat after startup/upload downloads the multilingual embedding model (~470 MB) once. If it cannot load, retrieval falls back to keyword matching automatically.
- Scanned (image-only) PDFs are rejected: there is no OCR.
- Page scraping only runs for public URLs on `SCRAPE_ALLOWED_DOMAINS` or the admin-configured official college website.
- Faculty directory lives under Campus services (category "faculty").
- API keys exist only in `backend/.env`; the frontend never sees them.

## Structure
```
backend/app/  main.py config.py database.py models.py schemas.py security.py seed.py
  routers/    auth content documents chat admin scraping_admin discover
  services/   rag.py gemini.py scrapingdog_service.py scrapingdog.py pipeline_service.py chat.py
frontend/src/ App.jsx auth.jsx api.js components.jsx components/ScrapingdogPanel.jsx pages/{Landing,Auth,Dashboard,Chat,Lists,Discover,Admin}.jsx
```
