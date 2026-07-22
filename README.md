# FBB Knowledge Hub

A production-quality **RAG (Retrieval-Augmented Generation) chatbot API** that answers developer questions grounded in FBB product documentation. **FBB Knowledge Hub - AI Assistant for Developer Support** is built as a portfolio project demonstrating end-to-end AI engineering, from vector search to streaming responses to containerized deployment.

> **Problem:** A developer lands on the FBB docs and asks "How do I configure a rolling deployment with health checks?" The answer exists, buried across multiple pages. This assistant surfaces it instantly, cited and grounded, without hallucinating.

## What it does

- Embeds user queries and retrieves the most semantically relevant doc passages (ChromaDB)
- Grounds the LLM answer in retrieved context only, never fabricates
- Returns source citations with every response
- Streams tokens one by one (SSE) for a ChatGPT-style experience
- Maintains multi-turn conversation history per session
- Returns empty sources when the answer is not in the docs (no false citations)
- Lets users upload `.md`, `.txt`, and `.pdf` documents from the UI and indexes them live

## Stack

| Layer | Tool | Why |
|---|---|---|
| API | FastAPI | Fast, async, auto-docs |
| Vector store | ChromaDB (local, persistent) | Zero-infra, Python-native |
| Embeddings | `all-MiniLM-L6-v2` (sentence-transformers) | Free, runs locally, no API key |
| LLM | Groq - Llama 3.1 8B Instant | Free tier, OpenAI-compatible |
| Packaging | Docker + Compose | One-command deployment |

## Project Structure

```text
ai-chatbot/
|- app/
|  |- models/             # Pydantic request/response schemas
|  |- routes/             # API route handlers (chat + document management)
|  `- services/
|     |- embedder.py      # sentence-transformers wrapper (lazy singleton)
|     |- vector_store.py  # ChromaDB wrapper (query, add, delete, list)
|     |- ingestion.py     # Shared extract -> chunk -> embed -> store pipeline
|     |- rag.py           # RAG query pipeline: embed -> retrieve -> prompt -> LLM
|     `- llm.py           # Groq LLM client with conversation history
|- docs/knowledge-base/   # FBB Markdown docs (the seed RAG corpus)
|- scripts/ingest.py      # Batch ingestion of the seed corpus
|- tests/                 # pytest suite
|- Dockerfile
|- docker-compose.yml
`- pyproject.toml
```

---

## Quickstart - Docker (recommended)

**Prerequisites:** Docker Desktop, a free [Groq API key](https://console.groq.com)

```bash
git clone https://github.com/ferdinandbaguio/ai-chatbot.git
cd ai-chatbot

# 1. Add your API key
cp .env.example .env
# Edit .env: GROQ_API_KEY=your_key_here

# 2. Build the vector store (run once, or after editing docs)
python scripts/ingest.py

# 3. Start the server
docker compose up --build
```

API is live at `http://localhost:8000`. Interactive docs at `http://localhost:8000/docs`.

---

## Local Development

**Prerequisites:** [uv](https://docs.astral.sh/uv/)

```bash
# Install all dependencies (including dev tools)
uv sync --dev

# Ingest docs into ChromaDB
.venv/Scripts/python.exe scripts/ingest.py    # Windows
.venv/bin/python scripts/ingest.py            # Mac/Linux

# Start dev server with hot reload
.venv/Scripts/python.exe -m uvicorn main:app --reload
```

**Run tests:**

```bash
.venv/Scripts/python.exe -m pytest
```

### Frontend UI (React + Vite)

```bash
cd frontend
npm install
npm run dev
```

The UI defaults to `http://localhost:5173` and streams responses from `http://localhost:8000/api/v1`.

To target a different backend URL, create `frontend/.env` with:

```bash
VITE_API_BASE_URL=http://localhost:8000/api/v1
```

**Update the knowledge base:**

There are two ways to add documents to the vector store:

1. **Batch (seed corpus):** Edit or add Markdown files in `docs/knowledge-base/`, then re-run `scripts/ingest.py`. This wipes and rebuilds the collection from the folder.
2. **Live upload (ad-hoc):** Use the **Upload Documents** panel in the UI, or `POST /api/v1/documents`. Uploaded `.md`, `.txt`, or `.pdf` files are chunked, embedded, and indexed immediately without a restart. Re-uploading the same filename replaces its previous chunks.

---

## API

### `POST /api/v1/chat` - Standard response

```json
// Request
{
    "message": "How do I configure a rolling deployment?",
    "conversation_id": "optional-uuid-for-follow-ups"
}

// Response
{
    "reply": "To configure a rolling deployment, set strategy: rolling in your fbb.yaml... [deployments.md]",
    "conversation_id": "620fab82-3c1a-4d2e-a8f0-1234abcd5678",
    "sources": ["deployments.md"]
}
```

### `POST /api/v1/chat/stream` - Streaming (SSE)

Returns a `text/event-stream` response. Each line is a JSON event:

```text
data: {"type": "token", "token": "To"}
data: {"type": "token", "token": " configure"}
...
data: {"type": "done", "conversation_id": "620fab82-...", "sources": ["deployments.md"]}
```

`sources` is empty when the LLM determines the answer is not in the docs.

### `POST /api/v1/documents` - Upload & index a document

Multipart form upload of a single file. Supported types: `.md`, `.markdown`, `.txt`, `.pdf` (max 10 MB). The file is parsed to text, chunked (300 words, 50-word overlap), embedded, and stored in the `fbb-docs` collection. Re-uploading the same filename replaces its earlier chunks.

```bash
curl -F "file=@notes.pdf" http://localhost:8000/api/v1/documents
```

```json
// Response
{
    "source": "notes.pdf",
    "chunks": 12,
    "message": "Indexed 'notes.pdf' into 12 chunks."
}
```

### `GET /api/v1/documents` - List indexed documents

```json
{
    "documents": [
        {"source": "deployments.md", "chunks": 8},
        {"source": "notes.pdf", "chunks": 12}
    ]
}
```

### `DELETE /api/v1/documents/{source}` - Remove a document

Removes every chunk belonging to `source` from the index.

```json
{"source": "notes.pdf", "message": "Removed 'notes.pdf' from the index."}
```

### `GET /health`

```json
{"status": "ok"}
```

---

## Architecture

```text
User query
    -> embedder.py      (sentence-transformers)
    -> vector_store.py  (ChromaDB similarity search)
    -> rag.py           (grounded prompt construction)
    -> llm.py           (Groq chat completion)
    -> routes/chat.py   (JSON or SSE response)
```

