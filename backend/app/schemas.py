from datetime import date
from pydantic import BaseModel, EmailStr, Field

class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    roll_no: str = ""
    department: str = ""
    year: int = Field(default=1, ge=1, le=6)

class LoginIn(BaseModel):
    email: EmailStr
    password: str

class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    language: str = Field(default="en", pattern="^(en|hi)$")

class NoticeIn(BaseModel):
    title: str = Field(min_length=2, max_length=250)
    content: str = ""
    category: str = "general"
    important_date: date | None = None

class EventIn(BaseModel):
    title: str = Field(min_length=2, max_length=250)
    description: str = ""
    event_date: date | None = None
    venue: str = ""
    kind: str = "event"

class AcademicIn(BaseModel):
    title: str = Field(min_length=2, max_length=250)
    details: str = ""
    kind: str = "exam"
    department: str = ""
    due_date: date | None = None

class ServiceIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    category: str = "facility"
    details: str = ""
    timings: str = ""
    contact: str = ""


class CollegeConfigIn(BaseModel):
    college_name: str = Field(default="", max_length=200)
    official_website: str = Field(default="", max_length=500)
    departments: str = Field(default="MCA, BCA, CSE, AI/ML", max_length=500)
    search_keywords: str = Field(
        default="Python, Java, AI/ML, Hackathon, Workshop, Placement, Internship",
        max_length=800,
    )
    country: str = Field(default="in", min_length=2, max_length=10)
    google_domain: str = Field(default="google.co.in", max_length=60)
    scraping_interval_minutes: int = Field(default=360, ge=15, le=10080)
    max_credits_per_run: int = Field(default=30, ge=1, le=500)
    daily_credit_limit: int = Field(default=100, ge=5, le=5000)
    auto_scrape_enabled: bool = False


class ScrapedSourceIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    source_type: str = Field(pattern="^(google_search|google_news|google_jobs|web_scrape)$")
    category: str = Field(default="events", max_length=40)
    query_or_url: str = Field(min_length=2, max_length=800)
    is_active: bool = True


class VerifyItemIn(BaseModel):
    status: str = Field(pattern="^(approved|rejected|pending)$")


class TestApiIn(BaseModel):
    query_or_url: str = Field(default="", max_length=800)
    dynamic: bool = False
    wait: int = Field(default=0, ge=0, le=35000)
    formats: str = Field(default="", max_length=60)


class RunPipelineIn(BaseModel):
    source_ids: list[int] | None = None
    background: bool = True


class MarkReadIn(BaseModel):
    notification_ids: list[int] | None = None
