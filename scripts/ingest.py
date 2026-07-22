"""
Ingestion pipeline: load â†’ chunk â†’ embed â†’ store

Run this once (or whenever docs change) to populate the vector store.
It is intentionally a standalone script, not part of the API server.
That separation matters: ingestion is a batch job; the API is a live service.
"""

import os
import sys
from pathlib import Path

# Allow importing from the project root
sys.path.insert(0, str(Path(__file__).parent.parent))

# Use the OS certificate store for TLS so the embedding model can download
# behind corporate networks that intercept HTTPS.
try:
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass

import chromadb
from sentence_transformers import SentenceTransformer

# â”€â”€ Constants â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

KNOWLEDGE_BASE_DIR = Path(__file__).parent.parent / "docs" / "knowledge-base"
CHROMA_DIR = Path(__file__).parent.parent / ".chroma"
COLLECTION_NAME = "fbb-docs"

# Chunking parameters.
# CHUNK_SIZE: target token count per chunk. Smaller = more precise retrieval
#   but less context per chunk. 300 is a reasonable starting point.
# CHUNK_OVERLAP: tokens shared between adjacent chunks. Prevents a sentence
#   that straddles a boundary from being split in half and losing meaning.
CHUNK_SIZE = 300
CHUNK_OVERLAP = 50


# â”€â”€ Chunking â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

def chunk_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """
    Split text into overlapping chunks by word count (a good proxy for tokens).

    Why words, not characters? Because the embedding model's context limit is
    in tokens, and tokens â‰ˆ words for English text. Exact tokenisation would
    need the model's tokeniser â€” words are a simple, good-enough approximation.
    """
    words = text.split()
    chunks = []
    start = 0

    while start < len(words):
        end = start + chunk_size
        chunk = " ".join(words[start:end])
        chunks.append(chunk)
        # Move forward by (chunk_size - overlap) so the next chunk shares
        # 'overlap' words with this one.
        start += chunk_size - overlap

    return chunks


# â”€â”€ Document loading â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

def load_markdown_files(directory: Path) -> list[dict]:
    """
    Load all .md files from the knowledge base directory.
    Returns a list of {source, text} dicts.
    """
    documents = []
    for path in sorted(directory.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        documents.append({"source": path.name, "text": text})
        print(f"  Loaded: {path.name} ({len(text.split())} words)")
    return documents


# â”€â”€ Main pipeline â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

def ingest():
    print("=== FBB RAG Ingestion Pipeline ===\n")

    # 1. Load documents
    print("Step 1: Loading documents...")
    documents = load_markdown_files(KNOWLEDGE_BASE_DIR)
    print(f"  â†’ {len(documents)} documents loaded\n")

    # 2. Chunk documents
    print("Step 2: Chunking documents...")
    all_chunks = []      # chunk text
    all_metadata = []    # which doc each chunk came from
    all_ids = []         # unique ID per chunk (ChromaDB requires this)

    for doc in documents:
        chunks = chunk_text(doc["text"])
        for i, chunk in enumerate(chunks):
            chunk_id = f"{doc['source']}::chunk_{i}"
            all_chunks.append(chunk)
            all_metadata.append({"source": doc["source"]})
            all_ids.append(chunk_id)

    print(f"  â†’ {len(all_chunks)} chunks created\n")

    # 3. Embed chunks
    # We load the model once and embed all chunks in a batch â€” much faster
    # than embedding one at a time. The model runs locally, no API call needed.
    print("Step 3: Embedding chunks (this takes a moment on first run)...")
    model = SentenceTransformer("all-MiniLM-L6-v2")
    embeddings = model.encode(all_chunks, show_progress_bar=True)
    print(f"  â†’ {len(embeddings)} embeddings generated (dim={embeddings.shape[1]})\n")

    # 4. Store in ChromaDB
    # PersistentClient saves to disk at CHROMA_DIR â€” survives restarts.
    # We delete and recreate the collection on each ingest run so that
    # doc updates are reflected cleanly (no stale chunks).
    print("Step 4: Storing in ChromaDB...")
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))

    # Re-index the knowledge-base docs WITHOUT wiping the whole collection.
    # Using get_or_create keeps any documents uploaded through the API (which
    # live in the same collection) intact across re-runs.
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        # cosine similarity is standard for semantic search with
        # sentence-transformers. It measures angle between vectors,
        # not magnitude â€” so longer chunks don't dominate.
        metadata={"hnsw:space": "cosine"},
    )

    # Clear only the chunks belonging to the KB docs we're about to re-add.
    # This makes re-ingest idempotent (no stale/duplicate chunks) while
    # leaving uploaded documents untouched.
    kb_sources = sorted({meta["source"] for meta in all_metadata})
    for source in kb_sources:
        collection.delete(where={"source": source})

    # ChromaDB's add() expects lists, and embeddings must be plain Python lists
    collection.add(
        documents=all_chunks,
        embeddings=embeddings.tolist(),
        metadatas=all_metadata,
        ids=all_ids,
    )

    print(f"  â†’ {collection.count()} chunks stored in '{COLLECTION_NAME}'\n")
    print("=== Ingestion complete ===")
    print(f"Vector store saved to: {CHROMA_DIR}")


if __name__ == "__main__":
    ingest()

