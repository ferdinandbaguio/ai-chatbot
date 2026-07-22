"""
Embedder service.

Loads the sentence-transformer model once at import time and keeps it
in memory for the lifetime of the process. Loading a model is expensive
(~1 second); embedding a query is cheap (milliseconds).

The same model MUST be used for both ingestion and queries.
If you change the model here, re-run scripts/ingest.py.
"""

from sentence_transformers import SentenceTransformer

MODEL_NAME = "all-MiniLM-L6-v2"

# Module-level singleton — loaded once, reused on every request.
_model: SentenceTransformer | None = None


def _get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)
    return _model


def embed(text: str) -> list[float]:
    """Embed a single string and return a plain Python list of floats."""
    model = _get_model()
    vector = model.encode(text)
    return vector.tolist()


def embed_many(texts: list[str]) -> list[list[float]]:
    """Embed a batch of strings at once. Faster than calling embed() in a loop."""
    if not texts:
        return []
    model = _get_model()
    vectors = model.encode(texts)
    return [vector.tolist() for vector in vectors]
