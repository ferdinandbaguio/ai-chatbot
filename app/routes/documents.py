"""
Document management routes.

Lets users upload knowledge-base documents from the UI and have them indexed
live, then list or remove what has been indexed. This complements the batch
script (scripts/ingest.py): the script seeds the curated corpus, while these
endpoints handle ad-hoc uploads.
"""

import logging

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.models.document import (
    DeleteResponse,
    DocumentListResponse,
    DocumentSummary,
    UploadResponse,
)
from app.services import ingestion, vector_store

router = APIRouter()
logger = logging.getLogger(__name__)

# 10 MB per file. Keeps a single request from exhausting memory during parsing.
MAX_UPLOAD_BYTES = 10 * 1024 * 1024


@router.post("/documents", response_model=UploadResponse)
async def upload_document(file: UploadFile = File(...)):
    """Upload one document (.md, .markdown, .txt, or .pdf) and index it."""
    filename = file.filename or ""
    if not filename.lower().endswith(ingestion.SUPPORTED_EXTENSIONS):
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type. Allowed: {', '.join(ingestion.SUPPORTED_EXTENSIONS)}.",
        )

    raw = await file.read()
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File exceeds the 10 MB upload limit.")

    try:
        chunk_count = ingestion.ingest_upload(filename, raw)
    except (ingestion.UnsupportedDocumentError, ingestion.EmptyDocumentError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception:
        logger.exception("Document upload failed for %s", filename)
        raise HTTPException(status_code=500, detail="Failed to index the document.")

    return UploadResponse(
        source=filename,
        chunks=chunk_count,
        message=f"Indexed '{filename}' into {chunk_count} chunks.",
    )


@router.get("/documents", response_model=DocumentListResponse)
async def list_documents():
    """List every indexed source document and its chunk count."""
    try:
        sources = vector_store.list_sources()
    except Exception:
        logger.exception("Failed to list documents")
        raise HTTPException(status_code=500, detail="Failed to list documents.")

    return DocumentListResponse(
        documents=[DocumentSummary(**item) for item in sources]
    )


@router.delete("/documents/{source}", response_model=DeleteResponse)
async def delete_document(source: str):
    """Remove all indexed chunks for a given source document."""
    try:
        vector_store.delete_source(source)
    except Exception:
        logger.exception("Failed to delete document %s", source)
        raise HTTPException(status_code=500, detail="Failed to delete the document.")

    return DeleteResponse(source=source, message=f"Removed '{source}' from the index.")
