"""Central application configuration loaded from environment variables."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Security
    secret_key: str = "dev-insecure-secret-change-me"
    access_token_expire_minutes: int = 10080
    algorithm: str = "HS256"

    # Database
    database_url: str = "sqlite:///./agritech.db"

    # Groq LLM
    groq_api_key: str = ""
    # Groq retires model IDs regularly (llama-3.1-8b-instant and llama-4-scout
    # now return 404). qwen3.8-27b is fast (~0.4s to first token) and handles
    # text, JSON mode and vision. If a model disappears, every call walks the
    # comma-separated fallback list instead of silently degrading to offline mode.
    groq_model: str = "qwen/qwen3.8-27b"
    groq_fallback_models: str = "openai/gpt-oss-120b,openai/gpt-oss-20b"
    groq_vision_model: str = "qwen/qwen3.8-27b"
    # Background JSON tasks (advisory, morning brief, diagnosis write-ups) use a
    # different model than chat + vision: Groq rate limits are per model, so this
    # keeps interactive features from competing with them for the same quota.
    groq_json_model: str = "openai/gpt-oss-120b"

    # Open-source local CV disease classifiers (Hugging Face image-classification)
    cv_local_enabled: bool = True
    cv_use_gpu: bool = False
    plant_disease_model: str = "linkanjarad/mobilenet_v2_1.0_224-plant-disease-identification"
    animal_disease_model: str = "SrimathiE21ALR044/Cattle_Skin_Disease"

    # Gemini embeddings
    gemini_api_key: str = ""
    # text-embedding-004 was retired from the Gemini API (shutdown listed for
    # 2026-01-14). gemini-embedding-001 is supported until 2028; 768 dims keeps
    # rows small (it supports 768/1536/3072).
    gemini_embedding_model: str = "models/gemini-embedding-001"
    gemini_embedding_dim: int = 768

    # News
    news_api_key: str = ""
    news_cache_ttl_seconds: int = 1800
    # Keyless live headlines via Google News RSS when NEWS_API_KEY is unset.
    # Google's feed terms limit it to personal/non-commercial use, so set a
    # NewsAPI key for commercial production use.
    news_rss_enabled: bool = True

    # Weather (Open-Meteo — free, no key) for the morning brief
    weather_enabled: bool = True
    weather_cache_ttl_seconds: int = 1800

    # Morning brief cache (per user + profile)
    briefing_cache_ttl_seconds: int = 3 * 3600

    # Firebase Authentication (optional). Provide EITHER a path to a service
    # account JSON via firebase_credentials_file, OR the raw JSON in
    # firebase_credentials_json. project_id is used as a fallback verifier.
    firebase_credentials_file: str = ""
    firebase_credentials_json: str = ""
    firebase_project_id: str = ""

    # CORS — comma-separated list of allowed frontend origins
    frontend_origin: str = "http://localhost:5173"
    # Also allowed: the Vercel production URL and this project's preview URLs.
    frontend_origin_regex: str = r"https://agritech-suite(-[a-z0-9-]+)?\.vercel\.app"

    # Demo mode: sample marketplace/community data + one-click sandbox accounts
    demo_enabled: bool = True

    @property
    def sqlalchemy_url(self) -> str:
        """Render/Heroku hand out postgres:// URLs; SQLAlchemy 2 needs postgresql://."""
        url = self.database_url
        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://"):]
        return url

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.frontend_origin.split(",") if o.strip()]

    @property
    def groq_models(self) -> list[str]:
        """Primary model first, then fallbacks, de-duplicated."""
        out: list[str] = []
        for m in [self.groq_model, *self.groq_fallback_models.split(","), self.groq_json_model]:
            m = m.strip()
            if m and m not in out:
                out.append(m)
        return out

    @property
    def groq_enabled(self) -> bool:
        return bool(self.groq_api_key)

    @property
    def gemini_enabled(self) -> bool:
        return bool(self.gemini_api_key)

    @property
    def firebase_enabled(self) -> bool:
        return bool(
            self.firebase_credentials_file
            or self.firebase_credentials_json
            or self.firebase_project_id
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
