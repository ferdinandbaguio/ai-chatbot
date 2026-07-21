# Orion Support Assistant

A production-quality **RAG (Retrieval-Augmented Generation) chatbot API** that answers developer questions grounded in Orion's product documentation. Built as a portfolio project demonstrating end-to-end AI engineering — from vector search to streaming responses to containerised deployment.

> **Problem:** A developer lands on the Orion docs and asks "How do I configure a rolling deployment with health checks?" The answer exists — buried across three pages. This assistant surfaces it instantly, cited and grounded, without hallucinating.

## What it does

- Embeds user queries and retrieves the most semantically relevant doc passages (ChromaDB)
- Grounds the LLM answer in retrieved context only — never fabricates
- Returns source citations with every response
- Streams tokens one by one (SSE) for a ChatGPT-style experience
- Maintains multi-turn conversation history per session
- Returns empty sources when the answer isn't in the docs (no false citations)

## Stack

| Layer | Tool | Why |
|---|---|---|
| API | FastAPI | Fast, async, auto-docs |
| Vector store | ChromaDB (local, persistent) | Zero-infra, Python-native |
| Embeddings | `all-MiniLM-L6-v2` (sentence-transformers) | Free, runs locally, no API key |
| LLM | Groq — Llama 3.1 8B Instant | Free tier, OpenAI-compatible |
| Packaging | Docker + Compose | One-command deployment |

## Project Structure

```
ai-chatbot/
├── app/
│   ├── models/             # Pydantic request/response schemas
│   ├── routes/             # API route handlers
│   └── services/
│       ├── embedder.py     # sentence-transformers wrapper (lazy singleton)
│       ├── vector_store.py # ChromaDB wrapper
│       ├── rag.py          # RAG query pipeline: embed → retrieve → prompt → LLM
│       └── llm.py          # Groq LLM client with conversation history
├── docs/knowledge-base/    # Orion Markdown docs (the RAG corpus)
├── scripts/ingest.py       # One-time ingestion: chunk → embed → store
├── tests/                  # pytest suite (10 tests, no API calls needed)
├── Dockerfile
├── docker-compose.yml
└── pyproject.toml
```

---

## Quickstart — Docker (recommended)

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

**Update the knowledge base:**
Edit or add Markdown files in `docs/knowledge-base/`, then re-run `scripts/ingest.py`.

---

## API

### `POST /api/v1/chat` — Standard response

```json
// Request
{
  "message": "How do I configure a rolling deployment?",
  "conversation_id": "optional-uuid-for-follow-ups"
}

// Response
{
  "reply": "To configure a rolling deployment, set strategy: rolling in your orion.yaml... [deployments.md]",
  "conversation_id": "620fab82-3c1a-4d2e-a8f0-1234abcd5678",
  "sources": ["deployments.md"]
}
```

### `POST /api/v1/chat/stream` — Streaming (SSE)

Returns a `text/event-stream` response. Each line is a JSON event:

```
data: {"type": "token", "token": "To"}
data: {"type": "token", "token": " configure"}
...
data: {"type": "done", "conversation_id": "620fab82-...", "sources": ["deployments.md"]}
```

`sources` is empty when the LLM determines the answer isn't in the docs.

### `GET /health`

```json
{"status": "ok"}
```

---

## Architecture

```
User query
    │
    ▼
embedder.py         ← sentence-transformers (local, free)
    │  query embedding (384-dim vector)
    ▼
vector_store.py     ← ChromaDB cosine similarity search
    │  top-5 relevant chunks + source metadata
    ▼
rag.py              ← builds grounded system prompt
    │  context-injected prompt
    ▼
llm.py              ← Groq API (Llama 3.1 8B)
    │  streamed tokens or full reply
    ▼
routes/chat.py      ← FastAPI response (JSON or SSE)
```
