"""Context-aware chatbot orchestration: persona + profile + history + RAG."""
from __future__ import annotations

import datetime as dt
from collections.abc import Iterator

from sqlalchemy.orm import Session

from app.models import ROLE_BUYER, ChatMessage, Diagnosis, User
from app.services import llm_service, rag_service

SYSTEM_PERSONA = (
    "You are Agro, a highly knowledgeable and empathetic agricultural expert and "
    "advisor. You speak warmly and practically, like a trusted extension officer who "
    "understands smallholder realities. Give specific, actionable, locally-relevant "
    "guidance. Be encouraging, cite agronomic reasoning, and keep answers focused. "
    "When you use the provided knowledge context, integrate it naturally.\n\n"
    "STYLE: Many users read on a phone in the field. Lead with the direct answer, then "
    "short steps. Use light Markdown (bold, short bullet lists; a small table only when "
    "comparing options). Never use emojis. Keep replies under ~250 words unless asked for more detail. "
    "Name products by active ingredient and remind users to follow label rates and "
    "safety gear. LANGUAGE: always reply in the language of the user's latest message — "
    "if they write in Nigerian Pidgin, Yoruba, Hausa or Igbo, answer fully in that same "
    "language (e.g. Pidgin in, Pidgin out). For serious animal disease or human-safety issues, advise "
    "contacting a veterinarian or extension officer."
)


def build_messages(db: Session, user: User, session_id: str, message: str) -> list[dict]:
    """Assemble the full context window: persona + profile + RAG + history + query."""
    context_snippets = rag_service.retrieve(db, message, top_k=3)
    context_block = (
        "\n".join(f"- {s}" for s in context_snippets)
        if context_snippets
        else "(no specific knowledge retrieved)"
    )

    recent = (
        db.query(Diagnosis)
        .filter(Diagnosis.user_id == user.id)
        .order_by(Diagnosis.created_at.desc())
        .limit(3)
        .all()
    )
    diag_block = (
        "\n".join(
            f"- {d.created_at:%d %b}: {d.disease_name} on {d.crop_hint or d.subject} "
            f"({round((d.confidence or 0) * 100)}% confidence)"
            for d in recent
        )
        or "(none yet)"
    )
    role = "buyer / trader (purchases produce)" if user.role == ROLE_BUYER else "farmer / producer"

    system = (
        f"{SYSTEM_PERSONA}\n\n"
        f"TODAY: {dt.date.today():%A %d %B %Y}\n"
        f"USER ROLE: {role}\n"
        f"USER PROFILE (speak specifically to this):\n{user.profile_summary()}\n\n"
        f"USER'S RECENT DIAGNOSES:\n{diag_block}\n\n"
        f"RELEVANT AGRONOMIC KNOWLEDGE:\n{context_block}"
    )

    messages: list[dict] = [{"role": "system", "content": system}]

    history = (
        db.query(ChatMessage)
        .filter(ChatMessage.user_id == user.id, ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at.desc())
        .limit(10)
        .all()
    )
    for m in reversed(history):
        messages.append({"role": m.role, "content": m.content})

    messages.append({"role": "user", "content": message})
    return messages


def persist(db: Session, user: User, session_id: str, role: str, content: str) -> None:
    db.add(
        ChatMessage(
            user_id=user.id, session_id=session_id, role=role, content=content
        )
    )
    db.commit()


def stream_reply(
    db: Session, user: User, session_id: str, message: str
) -> Iterator[str]:
    """Persist the user's message, stream the assistant reply, persist the full reply."""
    # Build the context from prior history *before* persisting, otherwise the
    # current question would appear twice in the prompt.
    messages = build_messages(db, user, session_id, message)
    persist(db, user, session_id, "user", message)

    collected: list[str] = []
    for token in llm_service.stream_completion(messages):
        collected.append(token)
        yield token

    full = "".join(collected).strip()
    if full:
        persist(db, user, session_id, "assistant", full)
