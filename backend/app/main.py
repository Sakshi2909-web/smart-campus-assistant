from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .config import settings
from .database import Base, engine, SessionLocal
from . import models, seed
from .routers import auth, content, documents, chat, admin, scraping_admin, discover
from .services import pipeline_service

@asynccontextmanager
async def lifespan(app):
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed.run(db)
        pipeline_service.ensure_college_config(db)
    pipeline_service.start_scheduler()
    try:
        yield
    finally:
        pipeline_service.stop_scheduler()

app = FastAPI(title="AI-Powered Smart Campus Assistant", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()],
    allow_origin_regex=r"^https://smart-campus-assistant(-[a-z0-9-]+)?\.vercel\.app$",
    allow_methods=["*"],
    allow_headers=["*"],
)
for r in (auth, content, documents, chat, admin, scraping_admin, discover): app.include_router(r.router)

@app.get("/api/health")
def health(): return {"status": "ok"}
