"""
Ingestion service.

Shared, reusable pipeline for turning a raw document into stored,
searchable vector chunks:

    extract text -> chunk -> embed -> store

Both the batch script (scripts/ingest.py) and the live upload endpoint
(app/routes/documents.py) build on the same chunking rules here, so a
document uploaded through the UI is indexed exactly like one placed in
docs/knowledge-base/.
"""

from __future__ import annotations

import io

from app.services import embedder, vector_store

# Chunking parameters (kept in sync with scripts/ingest.py).
# CHUNK_SIZE: target word count per chunk (a good proxy for tokens).
# CHUNK_OVERLAP: words shared between adjacent chunks so a sentence that
#   straddles a boundary is not split in half and stripped of meaning.
CHUNK_SIZE = 300
CHUNK_OVERLAP = 50

# File extensions the upload pipeline knows how to read.
SUPPORTED_EXTENSIONS = (".md", ".markdown", ".txt", ".pdf")


class UnsupportedDocumentError(ValueError):
    """Raised when a file type cannot be parsed into text."""


class EmptyDocumentError(ValueError):
    """Raised when a document contains no extractable text."""


def chunk_text(
    text: str,
    chunk_size: int = CHUNK_SIZE,
    overlap: int = CHUNK_OVERLAP,
) -> list[str]:
    """Split text into overlapping word-based chunks."""
    words = text.split()
    chunks: list[str] = []
    start = 0

    while start < len(words):
        end = start + chunk_size
        chunks.append(" ".join(words[start:end]))
        start += chunk_size - overlap

    return chunks


def _extract_pdf_text(raw: bytes) -> str:
    """Extract text from a PDF byte payload using pypdf."""
    try:
        from pypdf import PdfReader
    except ImportError as exc:  # pragma: no cover - exercised only without pypdf
        raise UnsupportedDocumentError(
            "PDF support requires the 'pypdf' package to be installed."
        ) from exc

    reader = PdfReader(io.BytesIO(raw))
    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n\n".join(pages)


def extract_text(filename: str, raw: bytes) -> str:
    """Turn raw uploaded bytes into plain text based on the file extension."""
    lowered = filename.lower()

    if lowered.endswith(".pdf"):
        text = _extract_pdf_text(raw)
    elif lowered.endswith(SUPPORTED_EXTENSIONS):
        text = raw.decode("utf-8", errors="replace")
    else:
        raise UnsupportedDocumentError(
            f"Unsupported file type. Allowed: {', '.join(SUPPORTED_EXTENSIONS)}."
        )

    if not text.strip():
        raise EmptyDocumentError("The document contained no readable text.")

    return text


def ingest_text(source: str, text: str) -> int:
    """Chunk, embed, and store one document's text under a source name.

    Re-ingesting the same source replaces its previous chunks, so updates are
    clean and never leave stale passages behind.

    Returns the number of chunks stored.
    """
    if not text.strip():
        raise EmptyDocumentError("Cannot ingest an empty document.")

    chunks = chunk_text(text)
    embeddings = embedder.embed_many(chunks)
    metadatas = [{"source": source} for _ in chunks]
    ids = [f"{source}::chunk_{i}" for i in range(len(chunks))]

    # Replace any earlier version of this source before adding the new chunks.
    vector_store.delete_source(source)
    vector_store.add_documents(
        texts=chunks,
        embeddings=embeddings,
        metadatas=metadatas,
        ids=ids,
    )

    return len(chunks)


def ingest_upload(filename: str, raw: bytes) -> int:
    """Full upload pipeline: extract text from bytes, then ingest it.

    Returns the number of chunks stored.
    """
    text = extract_text(filename, raw)
    return ingest_text(filename, text)
