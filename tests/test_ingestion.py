"""Tests for the shared ingestion service (chunking, extraction, indexing)."""

import chromadb
import pytest

from app.services import ingestion, vector_store


@pytest.fixture
def temp_store(tmp_path, monkeypatch):
    """Point the vector store at a throwaway ChromaDB directory."""
    client = chromadb.PersistentClient(path=str(tmp_path / "chroma"))
    monkeypatch.setattr(vector_store, "_client", client)
    return client


# ── Chunking ────────────────────────────────────────────────────────────────

def test_chunk_text_respects_size_and_overlap():
    words = " ".join(f"w{i}" for i in range(700))
    chunks = ingestion.chunk_text(words, chunk_size=300, overlap=50)

    assert len(chunks) == 3
    # Overlap: last 50 words of chunk 0 reappear as first 50 of chunk 1.
    tail = chunks[0].split()[-50:]
    head = chunks[1].split()[:50]
    assert tail == head


def test_chunk_text_short_input_single_chunk():
    assert ingestion.chunk_text("just a few words") == ["just a few words"]


# ── Text extraction ─────────────────────────────────────────────────────────

def test_extract_text_from_txt():
    text = ingestion.extract_text("notes.txt", b"hello world")
    assert text == "hello world"


def test_extract_text_from_markdown():
    text = ingestion.extract_text("guide.md", b"# Title\n\nBody")
    assert "Title" in text


def test_extract_text_rejects_unsupported_extension():
    with pytest.raises(ingestion.UnsupportedDocumentError):
        ingestion.extract_text("archive.zip", b"binary")


def test_extract_text_rejects_empty_document():
    with pytest.raises(ingestion.EmptyDocumentError):
        ingestion.extract_text("blank.txt", b"   \n  ")


# ── Ingestion pipeline ──────────────────────────────────────────────────────

def test_ingest_text_stores_chunks(temp_store):
    words = " ".join(f"pricing plan cost {i}" for i in range(400))
    count = ingestion.ingest_text("pricing.txt", words)

    assert count >= 1
    sources = vector_store.list_sources()
    assert {"source": "pricing.txt", "chunks": count} in sources


def test_ingest_text_replaces_previous_version(temp_store):
    ingestion.ingest_text("doc.txt", "first version of the document text here")
    ingestion.ingest_text("doc.txt", "second completely different version text")

    sources = vector_store.list_sources()
    matching = [s for s in sources if s["source"] == "doc.txt"]
    # Only one logical document, not duplicated across two ingests.
    assert len(matching) == 1


def test_ingest_upload_end_to_end(temp_store):
    count = ingestion.ingest_upload("readme.md", b"# Heading\n\nSome content to index.")
    assert count == 1
    assert vector_store.list_sources() == [{"source": "readme.md", "chunks": 1}]


def test_delete_source_removes_document(temp_store):
    ingestion.ingest_upload("temp.txt", b"content that will be deleted soon")
    vector_store.delete_source("temp.txt")
    assert vector_store.list_sources() == []
