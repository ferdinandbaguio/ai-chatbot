"""
Tests for the vector store retrieval layer.

These tests verify that semantic search returns the right chunks.
The LLM is not involved â€” this is pure retrieval testing.

Seam: app.services.vector_store.query()
"""

import app.services.vector_store as vs
from tests.embedding_stub import embed_text


def test_deployment_query_returns_deployments_doc_first(test_collection, monkeypatch):
    """
    A question about rolling deployments should rank deployments.md highest.
    This verifies that semantic similarity places the right chunk at the top.
    """
    monkeypatch.setattr(vs, "_get_collection", lambda: test_collection)

    embedding = embed_text("How do I configure a rolling deployment?")
    results = vs.query(embedding, k=3)

    assert len(results) == 3
    assert results[0]["source"] == "deployments.md"


def test_pricing_query_returns_pricing_doc_first(test_collection, monkeypatch):
    """A question about cost should rank pricing.md highest."""
    monkeypatch.setattr(vs, "_get_collection", lambda: test_collection)

    embedding = embed_text("How much does the Growth plan cost?")
    results = vs.query(embedding, k=3)

    assert results[0]["source"] == "pricing.md"


def test_query_returns_text_and_source_keys(test_collection, monkeypatch):
    """Each result must have 'text' and 'source' â€” the contract the RAG layer depends on."""
    monkeypatch.setattr(vs, "_get_collection", lambda: test_collection)

    embedding = embed_text("authentication")
    results = vs.query(embedding, k=1)

    assert len(results) == 1
    assert "text" in results[0]
    assert "source" in results[0]


def test_k_limits_result_count(test_collection, monkeypatch):
    """query(k=2) should return exactly 2 results even if more are available."""
    monkeypatch.setattr(vs, "_get_collection", lambda: test_collection)

    embedding = embed_text("FBB")
    results = vs.query(embedding, k=2)

    assert len(results) == 2

