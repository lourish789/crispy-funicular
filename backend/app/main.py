"""AgriTech Suite — FastAPI application entry point."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import SessionLocal, init_db
from app.routers import (
    advisory,
    auth,
    briefing,
    chat,
    community,
    diagnosis,
    marketplace,
    news,
)
from app.services import (
    cv_model_service,
    demo_service,
    firebase_service,
    llm_service,
    rag_service,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        created = rag_service.seed_knowledge_base(db)
        if created:
            print(f"[AgriTech] Seeded {created} knowledge chunks for RAG.")
        if settings.demo_enabled and demo_service.seed(db):
            print("[AgriTech] Seeded demo marketplace and community data.")
    finally:
        db.close()
    # Load local CV models in the background so the first scan never blocks
    # on a model download (no-op when torch/transformers aren't installed).
    cv_model_service.warmup()
    yield


app = FastAPI(
    title="AgriTech Suite API",
    description="One-stop agricultural platform: diagnosis, advisory, morning brief, "
    "news, marketplace, community, and a context-aware AI assistant.",
    version="1.1.0",
    lifespan=lifespan,
)

# Auth uses Bearer tokens (not cookies), so credentials are not needed for CORS.
# FRONTEND_ORIGIN may be "*" or a comma-separated list of allowed origins.
_origins = settings.cors_origins
_allow_all = "*" in _origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if _allow_all else [*_origins, "http://localhost:5173", "http://127.0.0.1:5173"],
    allow_origin_regex=None if _allow_all else (settings.frontend_origin_regex or None),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in (auth, diagnosis, advisory, briefing, news, marketplace, community, chat):
    app.include_router(r.router)


@app.get("/")
def root():
    return {"name": "AgriTech Suite API", "status": "ok", "version": app.version, "docs": "/docs"}


@app.get("/api/health")
def health(deep: bool = False):
    """Service status. `?deep=true` makes a live Groq call to prove the LLM works."""
    out = {
        "status": "healthy",
        "llm": "groq:configured" if settings.groq_enabled else "offline-fallback",
        "llm_models": settings.groq_models,
        "vision_model": settings.groq_vision_model,
        "embeddings": "gemini:configured" if settings.gemini_enabled else "local-fallback",
        "news": "newsapi" if settings.news_api_key else ("google-news-rss" if settings.news_rss_enabled else "demo"),
        "weather": "open-meteo" if settings.weather_enabled else "disabled",
        "local_cv": cv_model_service.status(),
        "firebase_auth": firebase_service.status(),
    }
    if deep:
        out["llm_check"] = llm_service.ping()
    return out
