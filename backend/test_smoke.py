"""Run: python test_smoke.py  (uses a temp DB, mocks Gemini; no API keys needed)"""
import os, tempfile
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/t.db"
os.environ["SCRAPINGDOG_API_KEY"] = ""
from fastapi.testclient import TestClient
from reportlab.pdfgen import canvas
from app.main import app
from app.services import gemini

captured = {}
def fake(question, college_ctx, web_ctx, history, lang):
    captured.update(ctx=college_ctx, lang=lang); return "mock answer"
gemini.answer = fake

with TestClient(app) as c:
    r = c.post("/api/auth/register", json={"name": "Asha", "email": "asha@x.com", "password": "password1"})
    assert r.status_code == 201, r.text
    assert c.post("/api/auth/register", json={"name": "Asha", "email": "asha@x.com", "password": "password1"}).status_code == 409
    assert c.post("/api/auth/login", json={"email": "asha@x.com", "password": "bad"}).status_code == 401
    st = {"Authorization": "Bearer " + c.post("/api/auth/login", json={"email": "asha@x.com", "password": "password1"}).json()["token"]}
    ad = {"Authorization": "Bearer " + c.post("/api/auth/admin/login", json={"email": "admin@campus.edu", "password": "Admin@12345"}).json()["token"]}
    assert len(c.get("/api/notices", headers=st).json()) == 3
    assert c.get("/api/notices?q=holiday", headers=st).json()[0]["category"] == "holidays"
    assert c.post("/api/notices", json={"title": "x" * 3}, headers=st).status_code == 403
    assert c.get("/api/admin/stats", headers=st).status_code == 403
    n = c.post("/api/notices", json={"title": "Hostel", "category": "general"}, headers=ad).json()
    assert c.put(f"/api/notices/{n['id']}", json={"title": "Hostel 2"}, headers=ad).json()["title"] == "Hostel 2"
    assert c.delete(f"/api/notices/{n['id']}", headers=ad).status_code == 204
    pdf = os.path.join(tempfile.mkdtemp(), "n.pdf"); k = canvas.Canvas(pdf)
    k.drawString(72, 750, "Convocation ceremony will be held on 15/03/2027 in the Main Auditorium."); k.save()
    up = c.post("/api/documents", headers=ad, files={"file": ("n.pdf", open(pdf, "rb"), "application/pdf")},
                data={"title": "Convocation Notice", "category": "events", "create_notice": "true"})
    assert up.status_code == 201, up.text
    assert c.post("/api/documents", headers=ad, files={"file": ("a.txt", b"hi", "text/plain")}).status_code == 400
    r = c.post("/api/chat", json={"message": "When is the convocation ceremony?", "language": "hi"}, headers=st)
    assert r.status_code == 200, r.text
    assert any(s["title"] == "Convocation Notice" for s in r.json()["sources"]), r.json()
    assert "Main Auditorium" in captured["ctx"] and captured["lang"] == "hi"
    assert r.json()["web_used"] is False  # Scrapingdog off -> still works
    assert len(c.get("/api/chat/history", headers=st).json()) == 1
    assert c.post("/api/chat", json={"message": "hi"}, headers=ad).status_code == 403
    assert c.get("/api/admin/stats", headers=ad).json()["documents"] == 1
    print("ALL SMOKE TESTS PASSED")