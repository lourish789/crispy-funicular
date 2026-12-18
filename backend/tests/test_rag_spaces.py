"""RAG never compares vectors produced by different embedding models."""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import models  # noqa: F401  (register tables)
from app.database import Base
from app.models import KnowledgeChunk
from app.services import rag_service


def _session():
    engine = create_engine("sqlite://", future=True)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, future=True)()


def _fake_embed(space):
    """Embed by keyword so 'blight' text matches a 'blight' query, tagged with `space`."""
    def embed(text, task_type="retrieval_document"):
        t = text.lower()
        return space, [1.0 if "blight" in t else 0.0, 1.0 if "maize" in t else 0.0, 0.1]
    return embed


def test_legacy_rows_are_reembedded_into_the_query_space(monkeypatch):
    db = _session()
    # Rows from before spaces were recorded: bare lists, possibly another model.
    db.add_all([
        KnowledgeChunk(content="Tomato late blight spreads in wet weather", embedding=[0.0, 1.0, 0.0]),
        KnowledgeChunk(content="Maize needs nitrogen", embedding=[1.0, 0.0, 0.0]),
    ])
    db.commit()
    monkeypatch.setattr(rag_service, "embed", _fake_embed("gemini@768"))

    top = rag_service.retrieve(db, "what treats blight?", top_k=1)

    assert top == ["Tomato late blight spreads in wet weather"]
    stored = [c.embedding for c in db.query(KnowledgeChunk).all()]
    assert all(e["space"] == "gemini@768" for e in stored)


def test_switching_models_reembeds_instead_of_comparing(monkeypatch):
    db = _session()
    monkeypatch.setattr(rag_service, "embed", _fake_embed("old-model@768"))
    rag_service.add_document(db, "Tomato late blight spreads in wet weather")
    rag_service.add_document(db, "Maize needs nitrogen")

    monkeypatch.setattr(rag_service, "embed", _fake_embed("new-model@768"))
    assert rag_service.retrieve(db, "blight", top_k=1) == ["Tomato late blight spreads in wet weather"]
    assert {c.embedding["space"] for c in db.query(KnowledgeChunk).all()} == {"new-model@768"}


def test_chunk_skipped_when_reembedding_lands_in_another_space(monkeypatch):
    db = _session()
    db.add(KnowledgeChunk(content="Tomato late blight", embedding={"space": "local-hash-256", "values": [1.0]}))
    db.commit()

    calls = []

    def flapping(text, task_type="retrieval_document"):
        calls.append(task_type)
        # Query embeds with Gemini, then Gemini fails for the document.
        return ("gemini@768", [1.0, 0.0, 0.1]) if task_type == "retrieval_query" else ("local-hash-256", [1.0])

    monkeypatch.setattr(rag_service, "embed", flapping)
    assert rag_service.retrieve(db, "blight") == []
    assert db.query(KnowledgeChunk).one().embedding["space"] == "local-hash-256"
