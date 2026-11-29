"""Groq LLM integration with streaming, a model fallback chain, and graceful offline mode.

Two operational realities shape this module:

* Groq retires model IDs over time. Every call walks ``settings.groq_models``
  so a decommissioned model (404) degrades to the next one instead of silently
  dropping the platform into offline mode. Retired models are skipped from then on.
* Rate limits are per model (free tier: ~8K tokens/minute each). A 429 on one
  model therefore moves on to the next model's separate bucket, and JSON-style
  background tasks prefer a different model than interactive chat + vision so
  they don't compete for the same quota.
"""
from __future__ import annotations

import json
import re
import time
from collections.abc import Iterator

from app.config import settings

try:  # groq is optional at import time so the app boots without a key
    from groq import Groq
except Exception:  # pragma: no cover
    Groq = None  # type: ignore

_THINK_RE = re.compile(r"<think>.*?</think>\s*", re.DOTALL)
_working_model: str | None = None
_last_error: str | None = None
_retired: set[str] = set()


def _client():
    if not settings.groq_enabled or Groq is None:
        return None
    try:
        # No SDK-level retries: a 429 sleeps for the reset window, which is
        # slower than moving to the next model's separate quota.
        return Groq(api_key=settings.groq_api_key, timeout=40.0, max_retries=0)
    except Exception:
        return None


def _candidates(prefer: str | None = None) -> list[str]:
    models = settings.groq_models
    if prefer:
        models = [prefer] + [m for m in models if m != prefer]
    return [m for m in models if m not in _retired] or models


def _status(exc: Exception) -> int | None:
    return getattr(exc, "status_code", None)


def _should_try_next(exc: Exception) -> bool:
    """Retired model, unsupported mode, rate limit, server error or timeout."""
    status = _status(exc)
    if status in (401, 403):
        return False  # bad key: no model will work
    return status in (400, 404, 408, 409, 413, 422, 429, 500, 502, 503, 504) or status is None


def _create(client, prefer: str | None = None, **kwargs):
    """Call chat.completions.create, falling back across models."""
    global _working_model, _last_error
    err: Exception | None = None
    rate_limited = False
    for attempt in range(2):
        for model in _candidates(prefer):
            try:
                resp = client.chat.completions.create(model=model, **kwargs)
                _working_model = model
                _last_error = None
                return resp
            except Exception as exc:
                err = exc
                _last_error = f"{model}: {str(exc)[:200]}"
                status = _status(exc)
                if status == 404:
                    _retired.add(model)
                rate_limited = rate_limited or status == 429
                if not _should_try_next(exc):
                    raise
        # Every model was rate-limited: token buckets refill continuously, so one
        # short pause usually frees enough quota for a single request.
        if not rate_limited or attempt:
            break
        time.sleep(4)
    raise err or RuntimeError("No Groq model available")


def active_model() -> str | None:
    return _working_model


def strip_think(text: str) -> str:
    return _THINK_RE.sub("", text or "").strip()


def chat_completion(messages: list[dict], temperature: float = 0.4) -> str:
    """Non-streaming completion. Returns text, or a graceful fallback string."""
    client = _client()
    if client is None:
        return _offline_reply(messages)
    try:
        resp = _create(client, messages=messages, temperature=temperature, max_tokens=1024)
        return strip_think(resp.choices[0].message.content or "")
    except Exception as exc:  # network / rate-limit / auth failures
        return _offline_reply(messages, error=str(exc))


def stream_completion(messages: list[dict], temperature: float = 0.5) -> Iterator[str]:
    """Yield text tokens as they arrive from Groq. Falls back to a chunked reply."""
    client = _client()
    if client is None:
        yield from _offline_stream(messages)
        return
    try:
        stream = _create(
            client,
            messages=messages,
            temperature=temperature,
            max_tokens=1400,
            stream=True,
        )
    except Exception as exc:
        yield from _offline_stream(messages, error=str(exc))
        return

    # Suppress any <think>…</think> reasoning block a model may emit inline.
    in_think = False
    pending = ""
    try:
        for chunk in stream:
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta.content
            if not delta:
                continue
            pending += delta
            out = ""
            while pending:
                if in_think:
                    end = pending.find("</think>")
                    if end == -1:
                        pending = pending[-8:]  # keep a tail in case the tag is split
                        break
                    pending = pending[end + len("</think>"):].lstrip()
                    in_think = False
                else:
                    start = pending.find("<think>")
                    if start == -1:
                        # hold back a possible partial "<think" tag at the end
                        cut = pending.rfind("<")
                        if cut != -1 and "<think>".startswith(pending[cut:]):
                            out += pending[:cut]
                            pending = pending[cut:]
                        else:
                            out += pending
                            pending = ""
                        break
                    out += pending[:start]
                    pending = pending[start + len("<think>"):]
                    in_think = True
            if out:
                yield out
        if pending and not in_think:
            yield pending
    except Exception as exc:  # pragma: no cover - mid-stream network drop
        yield f"\n\n_(Connection interrupted: {str(exc)[:80]})_"


def json_completion(messages: list[dict], temperature: float = 0.2) -> dict:
    """Ask the model for JSON and parse it defensively."""
    client = _client()
    if client is None:
        return {}
    try:
        resp = _create(
            client,
            prefer=settings.groq_json_model,
            messages=messages,
            temperature=temperature,
            max_tokens=1500,
            response_format={"type": "json_object"},
        )
        return _extract_json(resp.choices[0].message.content or "{}")
    except Exception:
        # Some models reject json_object mode; retry once as plain text.
        try:
            resp = _create(client, prefer=settings.groq_json_model, messages=messages,
                           temperature=temperature, max_tokens=1500)
            return _extract_json(resp.choices[0].message.content or "{}")
        except Exception:
            return {}


def vision_completion(image_data_urls: list[str], prompt: str) -> dict:
    """Send image(s) to Groq's vision model and request structured JSON."""
    global _last_error
    client = _client()
    if client is None:
        return {}
    content: list[dict] = [{"type": "text", "text": prompt}]
    for url in image_data_urls[:3]:  # cap frames: images are token-heavy (8K TPM free tier)
        content.append({"type": "image_url", "image_url": {"url": url}})
    # Groq vision usually answers in 2-5s but has occasional long stalls. Two
    # short attempts beat one long wait (measured: stalls of 20-50s happen).
    fast = client.with_options(timeout=25.0, max_retries=0)
    for attempt in range(2):
        try:
            resp = fast.chat.completions.create(
                model=settings.groq_vision_model,
                messages=[{"role": "user", "content": content}],
                temperature=0.1,
                max_tokens=1024,
            )
            data = _extract_json(resp.choices[0].message.content or "{}")
            if data:
                return data
            _last_error = f"vision {settings.groq_vision_model}: unparseable reply"
        except Exception as exc:
            _last_error = f"vision {settings.groq_vision_model}: {str(exc)[:200]}"
            status = getattr(exc, "status_code", None)
            if status in (400, 401, 403, 404):
                break  # bad request / auth / retired model: retrying won't help
            if status == 429 and attempt == 0:
                time.sleep(_retry_after(exc, default=5.0, cap=10.0))
    return {}


def _retry_after(exc: Exception, default: float, cap: float) -> float:
    """Seconds to wait before retrying a rate-limited call (bounded)."""
    try:
        headers = exc.response.headers  # type: ignore[attr-defined]
        raw = headers.get("retry-after") or headers.get("x-ratelimit-reset-tokens") or ""
        raw = raw.strip().rstrip("s")
        return max(1.0, min(float(raw), cap))
    except Exception:
        return default


def ping() -> dict:
    """Live check used by /api/health?deep=true. Costs one tiny completion."""
    client = _client()
    if client is None:
        return {"ok": False, "reason": "GROQ_API_KEY not set"}
    try:
        resp = _create(
            client,
            messages=[{"role": "user", "content": "Reply with the single word: ok"}],
            max_tokens=5,
            temperature=0,
        )
        return {
            "ok": True,
            "model": _working_model,
            "reply": strip_think(resp.choices[0].message.content or ""),
        }
    except Exception as exc:
        return {"ok": False, "reason": str(exc)[:200], "last_error": _last_error}


def _extract_json(text: str) -> dict:
    text = strip_think(text)
    if text.startswith("```"):
        text = text.strip("`")
        text = text.split("\n", 1)[-1] if "\n" in text else text
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end != -1:
        try:
            data = json.loads(text[start : end + 1])
            return data if isinstance(data, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


# ---------- Offline / degraded-mode replies ----------
def _last_user(messages: list[dict]) -> str:
    for m in reversed(messages):
        if m.get("role") == "user":
            return m.get("content", "")
    return ""


def _offline_reply(messages: list[dict], error: str | None = None) -> str:
    q = _last_user(messages)
    note = (
        "The AI service is not configured yet (set GROQ_API_KEY). "
        if error is None
        else "The AI service is temporarily unavailable. "
    )
    return (
        f"{note}Here is general agronomic guidance for your question: "
        f'"{q[:180]}". Ensure balanced NPK nutrition, monitor soil moisture, '
        "scout weekly for pests and disease, rotate crops each season, and keep "
        "records of yields and costs so we can refine recommendations over time."
    )


def _offline_stream(messages: list[dict], error: str | None = None) -> Iterator[str]:
    for word in _offline_reply(messages, error).split(" "):
        yield word + " "
