"""
Shared test fixtures.

We use deterministic local embeddings so tests are fast, offline, and stable
on any machine. We use controlled fake documents to keep retrieval behavior
predictable.

The test collection lives in a temp directory and is thrown away after the
session. It never touches the production .chroma/ store.
"""

import pytest
import chromadb
from tests.embedding_stub import embed_text, embed_many

COLLECTION_NAME = "fbb-docs"

# Controlled test chunks - short enough to embed fast, distinct enough
# that semantic search returns the right one for each topic.
TEST_CHUNKS = [
    {
        "id": "deployments.md::0",
        "text": (
            "Rolling deployment replaces instances one at a time using max_unavailable "
            "and max_surge settings. Health checks must pass before the next instance "
            "is replaced. Use fbb rollback to revert."
        ),
        "source": "deployments.md",
    },
    {
        "id": "pricing.md::0",
        "text": (
            "Growth plan costs $99 per month and includes 20000 pipeline minutes, "
            "unlimited deployment environments, canary deployments, and SSO."
        ),
        "source": "pricing.md",
    },
    {
        "id": "quickstart.md::0",
        "text": (
            "Install the FBB CLI with npm install -g @fbb/cli, then run fbb login "
            "and fbb init to create your first pipeline configuration."
        ),
        "source": "quickstart.md",
    },
    {
        "id": "troubleshooting.md::0",
        "text": (
            "If the health check fails with 502, confirm your app listens on the "
            "expected port and that /health returns HTTP 200, not a redirect."
        ),
        "source": "troubleshooting.md",
    },
    {
        "id": "api-reference.md::0",
        "text": (
            "Trigger a pipeline run via POST /pipelines/{id}/runs. "
            "All API requests require an Authorization: Bearer token header."
        ),
        "source": "api-reference.md",
    },
]


@pytest.fixture(autouse=True)
def patch_embedder(monkeypatch):
    """Force tests to use deterministic local embeddings in every code path."""
    monkeypatch.setattr("app.services.embedder.embed", embed_text)
    monkeypatch.setattr("app.services.embedder.embed_many", embed_many)


@pytest.fixture(scope="session")
def test_collection(tmp_path_factory):
    """
    A ChromaDB collection populated with deterministic embeddings.

    scope=session: created once, reused by all tests in the session.
    This avoids re-embedding on every test and removes network dependencies.
    """
    chroma_dir = tmp_path_factory.mktemp("chroma")
    client = chromadb.PersistentClient(path=str(chroma_dir))
    collection = client.create_collection(
        COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )

    embeddings = [embed_text(chunk["text"]) for chunk in TEST_CHUNKS]
    collection.add(
        documents=[c["text"] for c in TEST_CHUNKS],
        embeddings=embeddings,
        metadatas=[{"source": c["source"]} for c in TEST_CHUNKS],
        ids=[c["id"] for c in TEST_CHUNKS],
    )
    return collection

