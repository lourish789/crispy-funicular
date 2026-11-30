"""End-to-end smoke tests exercising every endpoint via FastAPI TestClient.

Runs fully offline (no API keys) — services degrade gracefully, so these tests
validate the full request/response contract of the platform.
"""
import io
import os
import tempfile

os.environ.setdefault("DATABASE_URL", f"sqlite:///{tempfile.gettempdir()}/agritech_test.db")
# Keep the suite deterministic and offline even when backend/.env holds real keys:
# real environment variables take precedence over the .env file.
os.environ["GROQ_API_KEY"] = ""
os.environ["GEMINI_API_KEY"] = ""
os.environ["NEWS_API_KEY"] = ""
os.environ["NEWS_RSS_ENABLED"] = "false"
os.environ["WEATHER_ENABLED"] = "false"

import numpy as np
from fastapi.testclient import TestClient
from PIL import Image

# fresh DB per run
_db = os.environ["DATABASE_URL"].replace("sqlite:///", "")
if os.path.exists(_db):
    os.remove(_db)

from app.database import SessionLocal, init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.services import rag_service  # noqa: E402

# Ensure schema + RAG seed exist (lifespan does this in production).
init_db()
_seed_db = SessionLocal()
try:
    rag_service.seed_knowledge_base(_seed_db)
finally:
    _seed_db.close()

client = TestClient(app)


def _auth_headers(email="farmer@example.com", role="farmer"):
    r = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "full_name": "Test Farmer",
            "password": "secret123",
            "role": role,
        },
    )
    if r.status_code == 400:  # already registered
        r = client.post("/api/auth/login", json={"email": email, "password": "secret123"})
    token = r.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, token


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "healthy"


def test_auth_and_profile():
    headers, _ = _auth_headers()
    r = client.put(
        "/api/auth/me",
        headers=headers,
        json={
            "location": "Ibadan, Nigeria",
            "country": "Nigeria",
            "farm_size_hectares": 1.5,
            "primary_crops": "maize,tomato",
            "farming_experience_years": 2,
        },
    )
    assert r.status_code == 200
    assert r.json()["location"] == "Ibadan, Nigeria"


def test_diagnosis_image():
    headers, _ = _auth_headers()
    # synthetic leaf image with brown lesions
    arr = np.zeros((120, 120, 3), dtype=np.uint8)
    arr[..., 1] = 160  # green
    arr[30:60, 30:60] = [120, 80, 40]  # brown patch
    img = Image.fromarray(arr)
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    buf.seek(0)
    r = client.post(
        "/api/diagnosis",
        headers=headers,
        files={"file": ("leaf.jpg", buf, "image/jpeg")},
        data={"crop_hint": "tomato"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert "disease_name" in body
    assert isinstance(body["prevention_strategies"], list)
    assert body["id"] and body["thumbnail"].startswith("data:image/jpeg;base64,")
    # history
    h = client.get("/api/diagnosis/history", headers=headers)
    assert h.status_code == 200 and len(h.json()) >= 1
    one = client.get(f"/api/diagnosis/{body['id']}", headers=headers)
    assert one.status_code == 200 and one.json()["disease_name"] == body["disease_name"]
    other, _ = _auth_headers("other@example.com")
    assert client.get(f"/api/diagnosis/{body['id']}", headers=other).status_code == 404


def test_diagnosis_rejects_empty_and_bad_files():
    headers, _ = _auth_headers()
    empty = client.post("/api/diagnosis", headers=headers,
                        files={"file": ("x.jpg", io.BytesIO(b""), "image/jpeg")})
    assert empty.status_code == 400
    junk = client.post("/api/diagnosis", headers=headers,
                       files={"file": ("x.jpg", io.BytesIO(b"not an image"), "image/jpeg")})
    assert junk.status_code == 200 and junk.json()["disease_name"] == "Inconclusive"


def test_open_source_cv_model():
    """When torch/transformers are installed, the local CV model is the detector."""
    import pytest

    from app.services import cv_model_service

    if not cv_model_service.deps_installed():
        pytest.skip("CV deps (torch/transformers) not installed")
    # Request handlers never block on model loading; load it up-front here.
    if cv_model_service.load("plant") is None:
        pytest.skip("plant CV model could not be loaded (offline?)")

    headers, _ = _auth_headers()
    arr = np.zeros((224, 224, 3), dtype=np.uint8)
    arr[..., 1] = 90
    arr[40:180, 40:180] = [120, 70, 35]
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="JPEG")
    buf.seek(0)
    r = client.post(
        "/api/diagnosis",
        headers=headers,
        files={"file": ("leaf.jpg", buf, "image/jpeg")},
        data={"subject": "plant"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["detector"] == "open-source-cv"
    assert body["model"] and "mobilenet" in body["model"].lower()
    assert isinstance(body["prevention_strategies"], list) and body["prevention_strategies"]


def test_roles_and_marketplace_sync():
    # A farmer's listing becomes a "sell" offer regardless of payload type.
    farmer_h, _ = _auth_headers("producer@example.com", role="farmer")
    me = client.get("/api/auth/me", headers=farmer_h).json()
    assert me["role"] == "farmer"
    r = client.post(
        "/api/marketplace/listings",
        headers=farmer_h,
        json={"title": "Yams", "description": "Fresh yam tubers", "category": "produce",
              "listing_type": "buy", "price": 10, "unit": "bag"},
    )
    assert r.status_code == 201 and r.json()["listing_type"] == "sell"

    # A buyer's listing becomes a "buy" request.
    buyer_h, _ = _auth_headers("consumer@example.com", role="buyer")
    assert client.get("/api/auth/me", headers=buyer_h).json()["role"] == "buyer"
    br = client.post(
        "/api/marketplace/listings",
        headers=buyer_h,
        json={"title": "Wanted: maize", "description": "Need 500kg", "category": "produce",
              "price": 5, "unit": "bag"},
    )
    assert br.status_code == 201 and br.json()["listing_type"] == "buy"

    # Role-synced feed: the buyer sees the farmer's sell offer.
    feed = client.get("/api/marketplace/feed", headers=buyer_h).json()
    assert any(li["listing_type"] == "sell" for li in feed)
    # The farmer sees the buyer's request.
    ffeed = client.get("/api/marketplace/feed", headers=farmer_h).json()
    assert any(li["listing_type"] == "buy" for li in ffeed)


def test_community_shows_author_role():
    headers, _ = _auth_headers("consumer@example.com", role="buyer")
    r = client.post(
        "/api/community/posts",
        headers=headers,
        json={"title": "Where to buy organic?", "body": "Looking for suppliers", "topic": "market"},
    )
    assert r.status_code == 201
    body = r.json()
    assert body["author_role"] == "buyer"
    assert body["author_name"]


def test_firebase_login_mocked(monkeypatch):
    from app.services import firebase_service

    monkeypatch.setattr(firebase_service, "enabled", lambda: True)
    monkeypatch.setattr(
        firebase_service,
        "verify_id_token",
        lambda tok: {"uid": "fb-uid-123", "email": "fbuser@example.com", "name": "FB User"},
    )
    r = client.post(
        "/api/auth/firebase", json={"id_token": "fake-token", "role": "buyer"}
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["user"]["email"] == "fbuser@example.com"
    assert data["user"]["role"] == "buyer"
    assert data["access_token"]
    # unconfigured -> 503
    monkeypatch.setattr(firebase_service, "enabled", lambda: False)
    r2 = client.post("/api/auth/firebase", json={"id_token": "x", "role": "farmer"})
    assert r2.status_code == 503

    # A federated user (no local password) attempting password login must get a
    # clean 401, not a 500 from an unidentifiable empty hash.
    login = client.post(
        "/api/auth/login",
        json={"email": "fbuser@example.com", "password": "whatever"},
    )
    assert login.status_code == 401


def test_advisory():
    headers, _ = _auth_headers()
    r = client.get("/api/advisory", headers=headers)
    assert r.status_code == 200
    body = r.json()
    for key in ("expand", "optimize", "improve", "give_up", "metrics", "summary"):
        assert key in body


def test_news():
    headers, _ = _auth_headers()
    r = client.get("/api/news", headers=headers)
    assert r.status_code == 200
    assert isinstance(r.json()["articles"], list)
    assert len(r.json()["articles"]) >= 1


def test_marketplace():
    headers, _ = _auth_headers()
    r = client.post(
        "/api/marketplace/listings",
        headers=headers,
        json={
            "title": "Fresh Tomatoes",
            "description": "50kg crates of ripe tomatoes",
            "category": "produce",
            "price": 20,
            "unit": "crate",
            "quantity": 50,
        },
    )
    assert r.status_code == 201, r.text
    lid = r.json()["id"]
    assert client.get("/api/marketplace/listings").status_code == 200
    got = client.get(f"/api/marketplace/listings/{lid}")
    assert got.status_code == 200 and got.json()["seller_name"] == "Test Farmer"
    assert client.get("/api/marketplace/my-listings", headers=headers).status_code == 200
    sold = client.patch(f"/api/marketplace/listings/{lid}", headers=headers, json={"status": "sold"})
    assert sold.status_code == 200 and sold.json()["status"] == "sold"
    # sold listings drop out of the public browse feed
    assert all(li["id"] != lid for li in client.get("/api/marketplace/listings").json())
    bad = client.patch(f"/api/marketplace/listings/{lid}", headers=headers, json={"status": "x"})
    assert bad.status_code == 422
    other, _ = _auth_headers("other@example.com")
    assert client.patch(f"/api/marketplace/listings/{lid}", headers=other,
                        json={"status": "active"}).status_code == 403
    assert client.delete(f"/api/marketplace/listings/{lid}", headers=headers).status_code == 204


def test_community():
    headers, _ = _auth_headers()
    r = client.post(
        "/api/community/posts",
        headers=headers,
        json={"title": "Best maize variety?", "body": "What do you recommend?", "topic": "crops"},
    )
    assert r.status_code == 201, r.text
    pid = r.json()["id"]
    c = client.post(
        f"/api/community/posts/{pid}/comments",
        headers=headers,
        json={"body": "Try TME 419"},
    )
    assert c.status_code == 201
    assert len(c.json()["comments"]) == 1
    like = client.post(f"/api/community/posts/{pid}/like", headers=headers)
    assert like.json()["likes"] == 1 and like.json()["liked_by_me"] is True
    # liking again toggles it off (one like per user)
    unlike = client.post(f"/api/community/posts/{pid}/like", headers=headers)
    assert unlike.json()["likes"] == 0 and unlike.json()["liked_by_me"] is False
    assert client.get("/api/community/posts").status_code == 200
    listed = client.get("/api/community/posts", headers=headers).json()
    assert any(p["id"] == pid for p in listed)
    # another user cannot delete it; the author can
    other, _ = _auth_headers("other@example.com")
    assert client.delete(f"/api/community/posts/{pid}", headers=other).status_code == 403
    assert client.delete(f"/api/community/posts/{pid}", headers=headers).status_code == 204


def test_chat_stream():
    headers, token = _auth_headers()
    # POST streaming
    with client.stream(
        "POST",
        "/api/chat/stream",
        headers=headers,
        json={"message": "How do I improve my maize yield?", "session_id": "s1"},
    ) as resp:
        assert resp.status_code == 200
        text = "".join(chunk for chunk in resp.iter_text())
    assert "event: start" in text
    assert "event: done" in text
    # GET SSE with token query param
    r = client.get(
        "/api/chat/stream",
        params={"message": "Tell me about crop rotation", "token": token, "session_id": "s1"},
    )
    assert r.status_code == 200
    # history persisted, and each question is stored exactly once
    h = client.get("/api/chat/history", headers=headers, params={"session_id": "s1"})
    assert h.status_code == 200 and len(h.json()) >= 2
    users = [m["content"] for m in h.json() if m["role"] == "user"]
    assert users.count("How do I improve my maize yield?") == 1
    # conversation list + delete
    sessions = client.get("/api/chat/sessions", headers=headers).json()
    s1 = next(s for s in sessions if s["session_id"] == "s1")
    assert s1["title"].startswith("How do I improve") and s1["message_count"] >= 2
    assert client.delete("/api/chat/sessions/s1", headers=headers).status_code == 204
    assert client.get("/api/chat/history", headers=headers, params={"session_id": "s1"}).json() == []
    # empty messages are rejected
    assert client.post("/api/chat/stream", headers=headers, json={"message": "  "}).status_code == 422


def test_morning_briefing_offline():
    headers, _ = _auth_headers()
    r = client.get("/api/briefing", headers=headers)
    assert r.status_code == 200, r.text
    b = r.json()
    for key in ("headline", "focus_today", "farm_tip", "highlights", "articles", "generated_by"):
        assert key in b
    assert b["generated_by"] == "rule-based"
    assert len(b["focus_today"]) == 3
    # second call is served from cache; refresh=true regenerates
    assert client.get("/api/briefing", headers=headers).json()["cached"] is True
    assert client.get("/api/briefing", headers=headers, params={"refresh": True}).json()["cached"] is False


def test_weather_disabled_returns_503():
    headers, _ = _auth_headers()
    r = client.get("/api/weather", headers=headers, params={"location": "Ibadan"})
    assert r.status_code == 503


def test_auth_required():
    for path in ("/api/briefing", "/api/advisory", "/api/news", "/api/chat/sessions",
                 "/api/diagnosis/history", "/api/marketplace/feed"):
        assert client.get(path).status_code == 401, path
    bad = client.get("/api/auth/me", headers={"Authorization": "Bearer nope"})
    assert bad.status_code == 401


def test_register_duplicate_and_bad_login():
    _auth_headers("dupe@example.com")
    r = client.post("/api/auth/register", json={"email": "dupe@example.com",
                    "full_name": "D", "password": "secret123"})
    assert r.status_code == 400
    r = client.post("/api/auth/login", json={"email": "dupe@example.com", "password": "wrong!!"})
    assert r.status_code == 401


def test_demo_login_creates_sandbox_with_sample_data():
    r = client.post("/api/auth/demo", json={"role": "farmer"})
    assert r.status_code == 201, r.text
    farmer = r.json()
    assert farmer["user"]["is_demo"] and farmer["user"]["role"] == "farmer"
    fh = {"Authorization": f"Bearer {farmer['access_token']}"}
    # each click is its own account, so visitors don't collide
    other = client.post("/api/auth/demo", json={"role": "farmer"}).json()
    assert other["user"]["email"] != farmer["user"]["email"]

    feed = client.get("/api/marketplace/feed", headers=fh).json()
    assert feed and all(l["listing_type"] == "buy" for l in feed)
    assert client.get("/api/marketplace/my-listings", headers=fh).json()
    assert client.get("/api/diagnosis/history", headers=fh).json()
    assert client.get("/api/community/posts", headers=fh).json()

    buyer = client.post("/api/auth/demo", json={"role": "buyer"}).json()
    bh = {"Authorization": f"Bearer {buyer['access_token']}"}
    feed = client.get("/api/marketplace/feed", headers=bh).json()
    assert feed and all(l["listing_type"] == "sell" for l in feed)
    # demo farmers' sample listings stay private, so the shared market isn't flooded
    assert not any(l["seller_name"] == "Demo Farmer" for l in feed)
    public = client.get("/api/marketplace/listings").json()
    assert not any(l["seller_name"] in ("Demo Farmer", "Demo Buyer") for l in public)

    # seed accounts have no password and can't be logged into
    r = client.post("/api/auth/login", json={"email": "amina.bello@example.com", "password": ""})
    assert r.status_code == 401


def test_cors_allows_vercel_frontend():
    for origin, ok in (("https://agritech-suite.vercel.app", True),
                       ("https://agritech-suite-abc123-flourishs-projects.vercel.app", True),
                       ("https://evil.vercel.app", False)):
        r = client.options("/api/auth/login", headers={
            "Origin": origin, "Access-Control-Request-Method": "POST"})
        assert (r.status_code == 200) is ok, origin
