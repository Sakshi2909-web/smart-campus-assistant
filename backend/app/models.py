from datetime import datetime, date
from sqlalchemy import String, Text, Integer, DateTime, Date, ForeignKey, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .database import Base

def now(): return datetime.utcnow()

class Student(Base):
    __tablename__ = "students"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(160), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    roll_no: Mapped[str] = mapped_column(String(40), default="")
    department: Mapped[str] = mapped_column(String(120), default="")
    year: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    chats = relationship("ChatMessage", back_populates="student", cascade="all, delete-orphan")

class Admin(Base):
    __tablename__ = "admins"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(160), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(200))

class Notice(Base):
    __tablename__ = "notices"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(250))
    content: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = mapped_column(String(40), default="general")  # examinations|holidays|events|academics|general
    important_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False)
    document_id: Mapped[int | None] = mapped_column(ForeignKey("documents.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

class Event(Base):
    __tablename__ = "events"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(250))
    description: Mapped[str] = mapped_column(Text, default="")
    event_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    venue: Mapped[str] = mapped_column(String(200), default="")
    kind: Mapped[str] = mapped_column(String(40), default="event")  # event|workshop|announcement
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False)

class AcademicInfo(Base):
    __tablename__ = "academic_info"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(250))
    details: Mapped[str] = mapped_column(Text, default="")
    kind: Mapped[str] = mapped_column(String(40), default="exam")  # exam|assignment|timetable|calendar
    department: Mapped[str] = mapped_column(String(120), default="")
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False)

class CampusService(Base):
    __tablename__ = "campus_services"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(40), default="facility")  # library|department|faculty|facility|contact
    details: Mapped[str] = mapped_column(Text, default="")
    timings: Mapped[str] = mapped_column(String(200), default="")
    contact: Mapped[str] = mapped_column(String(200), default="")
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False)

class Document(Base):
    __tablename__ = "documents"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(250))
    filename: Mapped[str] = mapped_column(String(250))
    category: Mapped[str] = mapped_column(String(40), default="general")
    pages: Mapped[int] = mapped_column(Integer, default=0)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    chunks = relationship("DocChunk", back_populates="document", cascade="all, delete-orphan")

class DocChunk(Base):
    __tablename__ = "doc_chunks"
    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    page: Mapped[int] = mapped_column(Integer, default=1)
    text: Mapped[str] = mapped_column(Text)
    document = relationship("Document", back_populates="chunks")

class ChatMessage(Base):
    __tablename__ = "chat_history"
    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"))
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)
    sources: Mapped[str] = mapped_column(Text, default="[]")  # JSON
    language: Mapped[str] = mapped_column(String(5), default="en")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    student = relationship("Student", back_populates="chats")


class CollegeConfig(Base):
    __tablename__ = "college_configs"
    id: Mapped[int] = mapped_column(primary_key=True)
    college_name: Mapped[str] = mapped_column(String(200), default="")
    official_website: Mapped[str] = mapped_column(String(500), default="")
    departments: Mapped[str] = mapped_column(Text, default="MCA, BCA, CSE, AI/ML")
    search_keywords: Mapped[str] = mapped_column(
        Text, default="Python, Java, AI/ML, Hackathon, Workshop, Placement, Internship"
    )
    country: Mapped[str] = mapped_column(String(10), default="in")
    google_domain: Mapped[str] = mapped_column(String(60), default="google.co.in")
    scraping_interval_minutes: Mapped[int] = mapped_column(Integer, default=360)
    max_credits_per_run: Mapped[int] = mapped_column(Integer, default=30)
    daily_credit_limit: Mapped[int] = mapped_column(Integer, default=100)
    auto_scrape_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now)


class ScrapedSource(Base):
    __tablename__ = "scraped_sources"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    source_type: Mapped[str] = mapped_column(String(40), index=True)  # google_search|google_news|google_jobs|web_scrape
    category: Mapped[str] = mapped_column(String(40), default="events")  # events|jobs|news|notices|academics|faculty
    query_or_url: Mapped[str] = mapped_column(String(800))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_custom: Mapped[bool] = mapped_column(Boolean, default=False)
    last_scraped_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_status: Mapped[str] = mapped_column(String(40), default="never")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class ScrapedEvent(Base):
    __tablename__ = "scraped_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(300))
    description: Mapped[str] = mapped_column(Text, default="")
    source_url: Mapped[str] = mapped_column(String(1000))
    canonical_url: Mapped[str] = mapped_column(String(1000), unique=True, index=True)
    content_fingerprint: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    source_name: Mapped[str] = mapped_column(String(200), default="")
    published_date: Mapped[str] = mapped_column(String(100), default="")
    scraped_date: Mapped[datetime] = mapped_column(DateTime, default=now)
    category: Mapped[str] = mapped_column(String(60), default="event")
    event_date: Mapped[str] = mapped_column(String(100), default="")
    venue: Mapped[str] = mapped_column(String(250), default="")
    organizer: Mapped[str] = mapped_column(String(200), default="")
    verification_status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    reviewed_by: Mapped[str] = mapped_column(String(160), default="")
    raw_response_ref: Mapped[str] = mapped_column(Text, default="")


class ScrapedJob(Base):
    __tablename__ = "scraped_jobs"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(300))
    description: Mapped[str] = mapped_column(Text, default="")
    company_name: Mapped[str] = mapped_column(String(200), default="")
    location: Mapped[str] = mapped_column(String(200), default="")
    job_type: Mapped[str] = mapped_column(String(80), default="")
    skills_matched: Mapped[str] = mapped_column(String(300), default="")
    apply_url: Mapped[str] = mapped_column(String(1000), default="")
    source_url: Mapped[str] = mapped_column(String(1000))
    canonical_url: Mapped[str] = mapped_column(String(1000), unique=True, index=True)
    content_fingerprint: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    source_name: Mapped[str] = mapped_column(String(200), default="")
    published_date: Mapped[str] = mapped_column(String(100), default="")
    scraped_date: Mapped[datetime] = mapped_column(DateTime, default=now)
    category: Mapped[str] = mapped_column(String(60), default="job")
    verification_status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    reviewed_by: Mapped[str] = mapped_column(String(160), default="")
    raw_response_ref: Mapped[str] = mapped_column(Text, default="")


class ScrapedNews(Base):
    __tablename__ = "scraped_news"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(300))
    description: Mapped[str] = mapped_column(Text, default="")
    source_url: Mapped[str] = mapped_column(String(1000))
    canonical_url: Mapped[str] = mapped_column(String(1000), unique=True, index=True)
    content_fingerprint: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    source_name: Mapped[str] = mapped_column(String(200), default="")
    author: Mapped[str] = mapped_column(String(200), default="")
    image_url: Mapped[str] = mapped_column(String(1000), default="")
    published_date: Mapped[str] = mapped_column(String(100), default="")
    scraped_date: Mapped[datetime] = mapped_column(DateTime, default=now)
    category: Mapped[str] = mapped_column(String(60), default="education")
    verification_status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    reviewed_by: Mapped[str] = mapped_column(String(160), default="")
    raw_response_ref: Mapped[str] = mapped_column(Text, default="")


class ScrapedNotice(Base):
    __tablename__ = "scraped_notices"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(300))
    description: Mapped[str] = mapped_column(Text, default="")
    source_url: Mapped[str] = mapped_column(String(1000))
    canonical_url: Mapped[str] = mapped_column(String(1000), unique=True, index=True)
    content_fingerprint: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    source_name: Mapped[str] = mapped_column(String(200), default="")
    department: Mapped[str] = mapped_column(String(120), default="")
    important_date: Mapped[str] = mapped_column(String(100), default="")
    published_date: Mapped[str] = mapped_column(String(100), default="")
    scraped_date: Mapped[datetime] = mapped_column(DateTime, default=now)
    category: Mapped[str] = mapped_column(String(60), default="notice")
    verification_status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    reviewed_by: Mapped[str] = mapped_column(String(160), default="")
    raw_response_ref: Mapped[str] = mapped_column(Text, default="")


class ScrapingLog(Base):
    __tablename__ = "scraping_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int | None] = mapped_column(ForeignKey("scraped_sources.id", ondelete="SET NULL"), nullable=True)
    api_type: Mapped[str] = mapped_column(String(40), index=True)
    endpoint: Mapped[str] = mapped_column(String(120), default="")
    query_or_url: Mapped[str] = mapped_column(String(800), default="")
    status: Mapped[str] = mapped_column(String(30), index=True)  # success|failed|skipped|cached
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    items_found: Mapped[int] = mapped_column(Integer, default=0)
    items_saved: Mapped[int] = mapped_column(Integer, default=0)
    duplicates_skipped: Mapped[int] = mapped_column(Integer, default=0)
    credits_estimated: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str] = mapped_column(Text, default="")
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    raw_snippet: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(300))
    message: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = mapped_column(String(40), default="notice")
    source_url: Mapped[str] = mapped_column(String(1000), default="")
    target_type: Mapped[str] = mapped_column(String(40), default="")
    target_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)


class NotificationRead(Base):
    __tablename__ = "notification_reads"
    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), index=True)
    notification_id: Mapped[int] = mapped_column(ForeignKey("notifications.id", ondelete="CASCADE"), index=True)
    read_at: Mapped[datetime] = mapped_column(DateTime, default=now)
