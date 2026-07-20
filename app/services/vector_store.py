"""
Vector store service.

A thin wrapper around ChromaDB. The rest of the app never imports
chromadb directly — all vector store concerns live here.

Why a wrapper? If we ever swap ChromaDB for Pinecone or pgvector,
only this file changes.
"""

from pathlib import Path
import chromadb

CHROMA_DIR = Path(__file__).parent.parent.parent / ".chroma"
COLLECTION_NAME = "orion-docs"

# Module-level client — one connection to ChromaDB per process.
_client: chromadb.PersistentClient | None = None


def _get_collection() -> chromadb.Collection:
    global _client
    if _client is None:
        _client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    return _client.get_collection(COLLECTION_NAME)


def query(text: str, embedding: list[float], k: int = 5) -> list[dict]:
    """
    Find the k most semantically similar chunks to the query.

    Returns a list of dicts with 'text' and 'source' keys.

    We accept the pre-computed embedding so this function stays pure
    (no hidden model call inside the vector store layer).
    """
    collection = _get_collection()

    results = collection.query(
        query_embeddings=[embedding],
        n_results=min(k, collection.count()),  # guard: don't ask for more than we have
        include=["documents", "metadatas"],
    )

    chunks = []
    for doc, meta in zip(results["documents"][0], results["metadatas"][0]):
        chunks.append({"text": doc, "source": meta["source"]})

    return chunks
