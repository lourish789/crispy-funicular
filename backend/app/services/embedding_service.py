"""Google Gemini Embedding integration — used EXCLUSIVELY for vectorization / RAG.

Per project requirement: Gemini is used only for embeddings, never for generation.
"""
from __future__ import annotations

import hashlib
import logging
import math

from app.config import settings

log = logging.getLogger("agritech.embeddings")

LOCAL_SPACE = "local-hash-256"

# google-genai replaces google-generativeai, which reached end of life in 2025.
try:
    from google import genai
    from google.genai import types as genai_types
except Exception:  # pragma: no cover
    genai = None  # type: ignore
    genai_types = None  # type: ignore

_client = None


def _get_client():
    """A google-genai client, or None when Gemini is off or the SDK is missing."""
    global _client
    if not settings.gemini_enabled or genai is None:
        return None
    if _client is None:
        try:
            _client = genai.Client(
                api_key=settings.gemini_api_key,
                # milliseconds: a slow call falls back instead of holding the request
                http_options=genai_types.HttpOptions(timeout=20_000),
            )
        except Exception as exc:
            log.warning("Could not create the Gemini client: %s", exc)
            return None
    return _client


def gemini_space() -> str:
    return f"{settings.gemini_embedding_model}@{settings.gemini_embedding_dim}"


def embed(text: str, task_type: str = "retrieval_document") -> tuple[str, list[float]]:
    """Return ``(space, vector)`` for `text`.

    ``space`` names the model that produced the vector. Vectors from different
    spaces must never be compared: a Gemini query against local-hash documents
    (or two Gemini models of the same size) gives meaningless similarities.

    Falls back to a deterministic local hashing embedding when Gemini is
    unavailable, so semantic search still functions (with reduced quality)
    and the app never crashes.
    """
    text = (text or "").strip()
    if not text:
        return LOCAL_SPACE, [0.0] * 256
    client = _get_client()
    if client is not None:
        try:
            result = client.models.embed_content(
                model=settings.gemini_embedding_model,
                contents=[text],
                config=genai_types.EmbedContentConfig(
                    task_type=task_type.upper(),
                    output_dimensionality=settings.gemini_embedding_dim,
                ),
            )
            emb = result.embeddings[0].values if result.embeddings else None
            if emb:
                return gemini_space(), list(emb)
            log.warning("Gemini returned an empty embedding; using local fallback")
        except Exception as exc:
            log.warning(
                "Gemini embedding (%s) failed, using local fallback: %s",
                settings.gemini_embedding_model,
                exc,
            )
    return LOCAL_SPACE, _fallback_embedding(text)


def embed_text(text: str, task_type: str = "retrieval_document") -> list[float]:
    return embed(text, task_type)[1]


def embed_query(text: str) -> list[float]:
    return embed_text(text, task_type="retrieval_query")


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b:
        return 0.0
    n = min(len(a), len(b))
    dot = sum(a[i] * b[i] for i in range(n))
    na = math.sqrt(sum(a[i] * a[i] for i in range(n)))
    nb = math.sqrt(sum(b[i] * b[i] for i in range(n)))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def _fallback_embedding(text: str, dim: int = 256) -> list[float]:
    """Deterministic bag-of-hashed-tokens embedding for offline/degraded mode."""
    vec = [0.0] * dim
    for token in text.lower().split():
        h = int(hashlib.md5(token.encode()).hexdigest(), 16)
        vec[h % dim] += 1.0
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]
