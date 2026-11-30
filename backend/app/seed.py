"""Demo data. Everything seeded here is flagged is_sample=True and shown as SAMPLE in the UI."""
from datetime import date, timedelta
from sqlalchemy.orm import Session
from . import models
from .config import settings
from .security import hash_pw

def run(db: Session):
    if not db.query(models.Admin).first():
        db.add(models.Admin(name="Campus Admin", email=settings.ADMIN_EMAIL.lower(), password_hash=hash_pw(settings.ADMIN_PASSWORD)))
    if not db.query(models.Notice).first():
        t = date.today()
        S = dict(is_sample=True)
        db.add_all([
            models.Notice(title="SAMPLE: Mid-semester examination schedule", category="examinations", important_date=t + timedelta(days=14),
                          content="Sample notice. Mid-semester exams begin on the date shown. Replace with the real schedule.", **S),
            models.Notice(title="SAMPLE: Winter break holidays", category="holidays", important_date=t + timedelta(days=30),
                          content="Sample notice. College remains closed during the winter break.", **S),
            models.Notice(title="SAMPLE: Fee submission reminder", category="academics", important_date=t + timedelta(days=7),
                          content="Sample notice. Last date for semester fee submission.", **S),
            models.Event(title="SAMPLE: Tech Fest Workshop", description="Sample workshop on web development.", event_date=t + timedelta(days=10), venue="Seminar Hall", kind="workshop", **S),
            models.Event(title="SAMPLE: Annual Sports Meet", description="Sample inter-department sports meet.", event_date=t + timedelta(days=21), venue="Main Ground", kind="event", **S),
            models.AcademicInfo(title="SAMPLE: Data Structures Assignment 2", details="Sample assignment.", kind="assignment", department="CSE", due_date=t + timedelta(days=5), **S),
            models.AcademicInfo(title="SAMPLE: CSE Semester 3 timetable", details="Sample: Mon-Fri 9:00-16:00.", kind="timetable", department="CSE", due_date=t + timedelta(days=1), **S),
            models.CampusService(name="SAMPLE: Central Library", category="library", details="Sample library details.", timings="9:00 AM - 6:00 PM (Mon-Sat)", contact="library@example.edu", **S),
            models.CampusService(name="SAMPLE: Computer Science Department", category="department", details="Sample department.", contact="cse@example.edu", **S),
            models.CampusService(name="SAMPLE: Dr. A. Sharma (Faculty)", category="faculty", details="Sample faculty entry.", contact="sharma@example.edu", timings="Office hours: 2-4 PM", **S),
            models.CampusService(name="SAMPLE: Student Cafeteria", category="facility", details="Sample facility.", timings="8:00 AM - 5:00 PM", **S),
            models.CampusService(name="SAMPLE: College Office", category="contact", details="Sample contact.", contact="+91-00000-00000", timings="10:00 AM - 5:00 PM", **S),
        ])
    db.commit()
