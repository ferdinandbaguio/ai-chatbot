"""
Vector store service.

A thin wrapper around ChromaDB. The rest of the app never imports
chromadb directly â€” all vector store concerns live here.

Why a wrapper? If we ever swap ChromaDB for Pinecone or pgvector,
only this file changes.
"""

from __future__ import annotations

from pathlib import Path
import chromadb

CHROMA_DIR = Path(__file__).parent.parent.parent / ".chroma"
COLLECTION_NAME = "fbb-docs"

# Module-level client â€” one connection to ChromaDB per process.
_client: chromadb.PersistentClient | None = None


def _get_client() -> chromadb.PersistentClient:
    global _client
    if _client is None:
        _client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    return _client


def _get_collection() -> chromadb.Collection:
    return _get_client().get_collection(COLLECTION_NAME)


def _get_or_create_collection() -> chromadb.Collection:
    """Return the collection, creating it (with cosine space) if it doesn't exist yet.

    Used by the upload path so the very first uploaded document can create the
    store even when scripts/ingest.py has never been run.
    """
    return _get_client().get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )


def query(embedding: list[float], k: int = 5) -> list[dict]:
    """
    Find the k most semantically similar chunks to the query embedding.

    Returns a list of dicts with 'text' and 'source' keys.
    """
    collection = _get_collection()

    count = collection.count()
    if count == 0:
        # Empty collection: nothing to retrieve. Return early instead of calling
        # query() with n_results=0, which newer ChromaDB rejects with a TypeError.
        return []

    results = collection.query(
        query_embeddings=[embedding],
        n_results=min(k, count),  # guard: don't ask for more than we have
        include=["documents", "metadatas"],
    )

    chunks = []
    for doc, meta in zip(results["documents"][0], results["metadatas"][0]):
        chunks.append({"text": doc, "source": meta["source"]})

    return chunks


def delete_source(source: str) -> None:
    """Remove every chunk that came from a given source document.

    Makes re-uploading the same filename idempotent: old chunks are cleared
    before the new ones are added, so answers never mix stale and fresh text.
    """
    collection = _get_or_create_collection()
    collection.delete(where={"source": source})


def add_documents(
    texts: list[str],
    embeddings: list[list[float]],
    metadatas: list[dict],
    ids: list[str],
) -> None:
    """Append pre-embedded chunks to the collection (creating it if needed)."""
    collection = _get_or_create_collection()
    collection.add(
        documents=texts,
        embeddings=embeddings,
        metadatas=metadatas,
        ids=ids,
    )


def list_sources() -> list[dict]:
    """Return each distinct source document and how many chunks it has."""
    collection = _get_or_create_collection()
    if collection.count() == 0:
        return []

    records = collection.get(include=["metadatas"])
    counts: dict[str, int] = {}
    for meta in records["metadatas"]:
        source = meta.get("source", "unknown")
        counts[source] = counts.get(source, 0) + 1

    return [
        {"source": source, "chunks": count}
        for source, count in sorted(counts.items())
    ]

