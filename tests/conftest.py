"""
Shared test fixtures.

We use REAL embeddings (sentence-transformers runs locally, free) so we
actually verify semantic retrieval. We use FAKE documents — short, controlled
passages — so tests are fast and results are deterministic.

The test collection lives in a temp directory and is thrown away after the
session. It never touches the production .chroma/ store.
"""

import pytest
import chromadb
from app.services.embedder import embed

COLLECTION_NAME = "orion-docs"

# Controlled test chunks — short enough to embed fast, distinct enough
# that semantic search returns the right one for each topic.
TEST_CHUNKS = [
    {
        "id": "deployments.md::0",
        "text": (
            "Rolling deployment replaces instances one at a time using max_unavailable "
            "and max_surge settings. Health checks must pass before the next instance "
            "is replaced. Use orion rollback to revert."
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
            "Install the Orion CLI with npm install -g @orion/cli, then run orion login "
            "and orion init to create your first pipeline configuration."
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


@pytest.fixture(scope="session")
def test_collection(tmp_path_factory):
    """
    A real ChromaDB collection populated with real embeddings of TEST_CHUNKS.

    scope=session: created once, reused by all tests in the session.
    This avoids re-embedding on every test (embedding takes ~1 second).
    """
    chroma_dir = tmp_path_factory.mktemp("chroma")
    client = chromadb.PersistentClient(path=str(chroma_dir))
    collection = client.create_collection(
        COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )

    embeddings = [embed(chunk["text"]) for chunk in TEST_CHUNKS]
    collection.add(
        documents=[c["text"] for c in TEST_CHUNKS],
        embeddings=embeddings,
        metadatas=[{"source": c["source"]} for c in TEST_CHUNKS],
        ids=[c["id"] for c in TEST_CHUNKS],
    )
    return collection
