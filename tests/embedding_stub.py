"""Deterministic embedding stub used by tests.

This keeps tests fully offline and stable across machines by avoiding model
downloads from external providers.
"""

from __future__ import annotations


TOPIC_TERMS: list[list[str]] = [
    ["deploy", "deployment", "rolling", "health", "rollback", "surge", "unavailable"],
    ["price", "pricing", "cost", "growth", "plan", "month", "minutes", "sso"],
    ["cli", "install", "login", "init", "quickstart", "pipeline", "npm"],
    ["troubleshoot", "error", "fails", "502", "port", "health", "redirect"],
    ["api", "authorization", "bearer", "token", "post", "runs", "endpoint"],
]


def embed_text(text: str) -> list[float]:
    """Return a lightweight semantic-like vector for predictable test retrieval."""
    lowered = text.lower()
    vector: list[float] = []
    for terms in TOPIC_TERMS:
        score = float(sum(lowered.count(term) for term in terms))
        vector.append(score)

    # Add a small bias term so empty vectors are still valid for Chroma.
    vector.append(1.0)
    return vector


def embed_many(texts: list[str]) -> list[list[float]]:
    """Batch counterpart of embed_text for the ingestion pipeline."""
    return [embed_text(text) for text in texts]
