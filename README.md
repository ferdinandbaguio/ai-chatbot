# Orion Support Assistant

A production-quality RAG (Retrieval-Augmented Generation) chatbot API built with **FastAPI**, **ChromaDB**, and **Groq (Llama 3)**. Answers questions grounded in Orion's product documentation — no hallucination, cited sources.

## Features

- Semantic search over a Markdown knowledge base (ChromaDB + sentence-transformers)
- Grounded answers — LLM only uses retrieved context, never fabricates
- Source citations returned with every response
- Multi-turn conversation history per session
- Clean REST API via FastAPI
- Dockerized for easy deployment

## Stack

| Layer | Tool |
|---|---|
| API | FastAPI |
| Vector store | ChromaDB (local, persistent) |
| Embeddings | `sentence-transformers` `all-MiniLM-L6-v2` (free, local) |
| LLM | Groq — Llama 3.1 8B Instant (free tier) |
| Doc parsing | Markdown + pypdf |

## Project Structure

```
ai-chatbot/
├── app/
│   ├── models/           # Pydantic request/response schemas
│   ├── routes/           # API route handlers
│   └── services/
│       ├── embedder.py   # sentence-transformers wrapper
│       ├── vector_store.py # ChromaDB wrapper
│       ├── rag.py        # RAG query pipeline
│       └── llm.py        # Groq LLM client
├── docs/
│   └── knowledge-base/   # Orion Markdown docs (the RAG corpus)
└── scripts/
    └── ingest.py         # One-time ingestion: chunk → embed → store
```

## Setup

**1. Install dependencies**
```bash
uv venv .venv
uv pip install -r requirements.txt
```

**2. Configure environment**
```bash
cp .env.example .env
# Edit .env and add your Groq API key (free at console.groq.com)
```

**3. Ingest the knowledge base**
```bash
.venv/Scripts/python.exe scripts/ingest.py   # Windows
# or
.venv/bin/python scripts/ingest.py           # Mac/Linux
```

**4. Start the server**
```bash
.venv/Scripts/python.exe -m uvicorn main:app --reload
```

**5. Try it**
```bash
curl -X POST http://localhost:8000/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "What deployment strategies does Orion support?"}'
```

## API

### `POST /api/v1/chat`

**Request**
```json
{
  "message": "How do I configure a rolling deployment?",
  "conversation_id": "optional-uuid-for-follow-ups"
}
```

**Response**
```json
{
  "reply": "To configure a rolling deployment... [deployments.md]",
  "conversation_id": "620fab82-...",
  "sources": ["deployments.md"]
}
```

### `GET /health`
Returns `{"status": "ok"}`.

Interactive docs: `http://localhost:8000/docs`

## Re-indexing

When you update docs in `docs/knowledge-base/`, re-run the ingestion script:
```bash
.venv/Scripts/python.exe scripts/ingest.py
```


## Features

- Multi-turn conversation with in-memory history
- Swappable system prompt per request
- OpenAI GPT-4o-mini (configurable)
- Dockerized for easy deployment
- Clean REST API via FastAPI

## Project Structure

```
ai-chatbot/
├── app/
│   ├── models/       # Pydantic request/response schemas
│   ├── routes/       # API route handlers
│   └── services/     # LLM integration (OpenAI)
├── main.py           # FastAPI app entry point
├── Dockerfile
├── requirements.txt
└── .env.example
```

## Getting Started

### 1. Clone & install dependencies

```bash
git clone https://github.com/YOUR_USERNAME/ai-chatbot.git
cd ai-chatbot
pip install -r requirements.txt
```

### 2. Set up environment variables

```bash
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY
```

### 3. Run the API

```bash
uvicorn main:app --reload
```

API docs available at: http://localhost:8000/docs

### 4. Run with Docker

```bash
docker build -t ai-chatbot .
docker run -p 8000:8000 --env-file .env ai-chatbot
```

## API Endpoints

| Method | Endpoint         | Description              |
|--------|------------------|--------------------------|
| GET    | `/health`        | Health check             |
| POST   | `/api/v1/chat`   | Send a chat message      |

### Example request

```json
POST /api/v1/chat
{
  "message": "What is RAG in AI?",
  "system_prompt": "You are an AI engineering tutor."
}
```

### Example response

```json
{
  "reply": "RAG stands for Retrieval-Augmented Generation...",
  "conversation_id": "abc123"
}
```

## Tech Stack

- [FastAPI](https://fastapi.tiangolo.com/)
- [OpenAI Python SDK](https://github.com/openai/openai-python)
- [Pydantic v2](https://docs.pydantic.dev/)
- [Docker](https://www.docker.com/)
