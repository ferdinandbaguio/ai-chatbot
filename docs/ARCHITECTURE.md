# FBB Knowledge Hub — Architecture & Learning Guide

A complete, beginner-friendly walkthrough of this codebase. Read it top to bottom
once to understand the whole system, then use it as a reference when explaining the
architecture, hunting bugs, or reusing the patterns (FastAPI endpoints, LLM calls,
vector database access, error handling).

---

## 1. The 30-second mental model

This is a **RAG chatbot**. RAG = *Retrieval-Augmented Generation*. Instead of letting
the LLM answer from its own memory (which invents facts), we:

1. **Retrieve** the most relevant passages from *our own docs*.
2. **Augment** the LLM prompt with those passages.
3. **Generate** an answer grounded in them, with citations.

```
User question
   │
   ▼
[embed the question]  ── turns text into a vector (list of numbers)
   │
   ▼
[search the vector DB] ── finds the doc chunks whose vectors are closest
   │
   ▼
[build a prompt]      ── "Answer using ONLY these passages: ..."
   │
   ▼
[call the LLM]        ── Groq (Llama 3.1) writes the answer
   │
   ▼
Answer + source citations  ──► streamed back to the browser
```

Two data flows exist:
- **Query flow** (live): question → answer. Runs on every chat message.
- **Ingestion flow** (batch/upload): document → stored vectors. Runs when docs change.

---

## 2. Why an embedding + a vector database?

A computer can't "search by meaning" with plain text matching. So we convert every
piece of text into an **embedding**: a fixed-length list of 384 numbers that captures
its meaning. Texts with similar meaning have vectors that are numerically close.

- The **embedder** (`all-MiniLM-L6-v2`) produces those vectors. It runs locally, free.
- The **vector database** (ChromaDB) stores vectors and finds the closest ones fast
  using **cosine similarity** (the angle between two vectors — smaller angle = more similar).

The single most important rule: **the same embedding model must be used for both
storing documents and searching them.** Different models = incompatible number spaces
= garbage results.

---

## 3. File-by-file reference

### Entry point

#### [main.py](main.py) — the application entry point
Creates the FastAPI app and wires everything together.
- Loads `.env` **first** (`load_dotenv()`) so environment variables exist before any
  module reads them. Order matters here — this is why it's the very first line.
- Injects `truststore` so HTTPS works behind corporate networks (see §7).
- Adds **CORS middleware** so the browser UI (a different origin) is allowed to call the API.
- Registers two routers under the `/api/v1` prefix: chat and documents.
- Exposes `GET /health` — a trivial endpoint to check "is the server up?".

Key idea: `main.py` does *assembly*, not logic. All real work lives in `app/`.

### Routes (the HTTP layer — thin)

#### [app/routes/chat.py](app/routes/chat.py) — chat endpoints
Two endpoints:
- `POST /api/v1/chat` — returns the full answer as JSON once it's ready.
- `POST /api/v1/chat/stream` — streams the answer token-by-token via **SSE**
  (Server-Sent Events), giving the ChatGPT-style typing effect.

Routes are deliberately **thin**: they parse the request, call a service, and shape the
response. They contain no AI logic. That lives in the services.

#### [app/routes/documents.py](app/routes/documents.py) — document management endpoints
- `POST /api/v1/documents` — upload a file (`.md`, `.txt`, `.pdf`), index it live.
- `GET /api/v1/documents` — list what's currently indexed.
- `DELETE /api/v1/documents/{source}` — remove a document from the index.

This is where upload validation lives (file type, 10 MB size cap) and where errors are
translated into the right HTTP status codes.

### Models (the data shapes)

#### [app/models/chat.py](app/models/chat.py)
Pydantic models define the **contract** between client and server. FastAPI uses them to
validate incoming JSON automatically and to generate the `/docs` API page.
- `ChatRequest` — what the client sends (`message`, optional `conversation_id`).
- `ChatResponse` — what we return (`reply`, `conversation_id`, `sources`).
- `ChatMessage` — one turn in a conversation (`role` + `content`).

#### [app/models/document.py](app/models/document.py)
Response shapes for the upload/list/delete endpoints (`UploadResponse`,
`DocumentListResponse`, `DocumentSummary`, `DeleteResponse`).

### Services (where the real work happens)

#### [app/services/embedder.py](app/services/embedder.py) — text → vectors
- Loads the sentence-transformer model **once** (a lazy singleton — see §6) because
  loading is slow (~1s) but embedding is fast (ms).
- `embed(text)` → one vector. `embed_many(texts)` → a batch of vectors (faster for uploads).

#### [app/services/vector_store.py](app/services/vector_store.py) — the database wrapper
A thin wrapper around ChromaDB. **Nothing else in the app imports `chromadb` directly.**
That's intentional: if we ever switch to Pinecone/pgvector, only this one file changes.
- `query(embedding, k)` — find the `k` closest chunks.
- `add_documents(...)` — store new chunks.
- `delete_source(source)` — remove all chunks from one document.
- `list_sources()` — summarize what's indexed.
- Two collection helpers: `_get_collection()` (read; fails if missing) and
  `_get_or_create_collection()` (write path; creates the store on first upload).

#### [app/services/llm.py](app/services/llm.py) — talking to the LLM
- Creates an `AsyncOpenAI` client pointed at Groq's OpenAI-compatible endpoint
  (`base_url="https://api.groq.com/openai/v1"`, `api_key` from `GROQ_API_KEY`).
- `get_chat_reply(...)` — one full response. `stream_chat_reply(...)` — yields tokens.
- Holds an **in-memory conversation store** (`conversations` dict) keyed by
  `conversation_id`, so follow-up questions have context. `_trim_history` caps memory
  so a long chat can't grow unbounded (a real bug this prevents — see §8).

#### [app/services/rag.py](app/services/rag.py) — the orchestrator (the "heart")
Ties embedder + vector store + llm together into the RAG pipeline:
1. embed the question → 2. retrieve chunks → 3. build a grounded system prompt →
4. call the LLM → 5. attach source citations.
- The **system prompt** instructs the LLM to answer *only* from the provided context and
  to say the exact sentinel phrase `NO_INFO_PHRASE` when the docs don't cover the question.
- `_filter_sources` returns `[]` when that sentinel is present, so we never show fake citations.

#### [app/services/ingestion.py](app/services/ingestion.py) — document → stored vectors
Shared pipeline used by *both* the upload endpoint and the batch script:
`extract text → chunk → embed → store`.
- `extract_text(filename, bytes)` — decodes `.md`/`.txt`, or parses `.pdf` via `pypdf`.
- `chunk_text(text)` — splits into ~300-word chunks with 50-word overlap (§9 explains why).
- `ingest_text(source, text)` — deletes any old version of that source, then stores fresh
  chunks (so re-uploading the same filename is clean, not duplicated).

### Scripts & frontend

#### [scripts/ingest.py](scripts/ingest.py) — batch ingestion
Standalone script that loads every `.md` in `docs/knowledge-base/`, chunks, embeds, and
**wipes + rebuilds** the collection. Run it whenever the curated docs change. It's a
*batch job*, deliberately separate from the live API.

#### [frontend/src/App.tsx](frontend/src/App.tsx) — the UI
React component that renders the chat console and the upload panel. It calls the API,
reads the SSE stream, and manages UI state (messages, streaming status, uploaded docs).

---

## 4. Trace a request end-to-end (chat)

Follow one question through the code. This is the mental map for debugging.

1. Browser `POST /api/v1/chat/stream` with `{ message, conversation_id }`.
2. [app/routes/chat.py](app/routes/chat.py) `chat_stream()` returns a `StreamingResponse`
   wrapping `stream_rag_reply(...)`.
3. [app/services/rag.py](app/services/rag.py) `stream_rag_reply()`:
   - `embedder.embed(message)` → query vector.
   - `vector_store.query(vector, k=5)` → 5 closest chunks.
   - `_build_context(chunks)` + `SYSTEM_PROMPT_TEMPLATE` → grounded prompt.
   - calls `stream_chat_reply(...)`.
4. [app/services/llm.py](app/services/llm.py) `stream_chat_reply()` calls Groq with
   `stream=True` and yields each token.
5. Back in `rag.py`, each token is wrapped as `data: {"type":"token",...}` and yielded.
6. When tokens finish, a final `data: {"type":"done","sources":[...]}` event is sent.
7. The browser appends tokens as they arrive and shows the source pills at the end.

To trace the **upload** flow instead: route `documents.py` → `ingestion.ingest_upload`
→ `extract_text` → `chunk_text` → `embedder.embed_many` → `vector_store.add_documents`.

---

## 5. Pattern: how to create a FastAPI endpoint

The reusable shape, taken from this codebase:

```python
from fastapi import APIRouter, HTTPException
from app.models.chat import ChatRequest, ChatResponse
from app.services.rag import get_rag_reply

router = APIRouter()  # a group of routes, mounted under a prefix in main.py

@router.post("/chat", response_model=ChatResponse)  # method + path + output contract
async def chat(request: ChatRequest):               # Pydantic validates the body for you
    try:
        reply, conversation_id, sources = await get_rag_reply(
            message=request.message,
            conversation_id=request.conversation_id,
        )
        return ChatResponse(reply=reply, conversation_id=conversation_id, sources=sources)
    except Exception:
        logging.getLogger(__name__).exception("Chat request failed")  # full trace in logs
        raise HTTPException(status_code=500, detail="An internal error occurred.")  # safe msg to client
```

Checklist when adding an endpoint:
1. Define request/response **Pydantic models** (the contract).
2. Put the logic in a **service**, not the route.
3. `@router.<method>("/path", response_model=...)`, `async def`, typed parameter.
4. Wrap risky work in `try/except`, log the real error, return a clean `HTTPException`.
5. Register the router in [main.py](main.py) with `app.include_router(...)`.

For **file uploads**, the parameter is `file: UploadFile = File(...)` and you `await file.read()`.
For **streaming**, return `StreamingResponse(generator, media_type="text/event-stream")`.

---

## 6. Pattern: the lazy singleton (used for the model and the DB client)

Expensive resources (the embedding model, the ChromaDB client, the LLM client) are
created **once, on first use**, then reused:

```python
_model = None                    # module-level cache

def _get_model():
    global _model
    if _model is None:           # first call: create it
        _model = SentenceTransformer(MODEL_NAME)
    return _model                # every later call: reuse it
```

Why: creating them is slow and/or needs env vars that may not be loaded at import time.
Lazy creation avoids import-time failures and makes tests easy to stub.

---

## 7. Pattern: how to call an LLM

```python
from openai import AsyncOpenAI

_client = None
def _get_client() -> AsyncOpenAI:
    global _client
    if _client is None:
        _client = AsyncOpenAI(
            api_key=os.getenv("GROQ_API_KEY"),           # secret from .env
            base_url="https://api.groq.com/openai/v1",   # Groq speaks the OpenAI API
        )
    return _client

# Non-streaming
response = await _get_client().chat.completions.create(
    model=os.getenv("GROQ_MODEL", "llama-3.1-8b-instant"),
    messages=[{"role": "system", "content": system_prompt},
              {"role": "user",   "content": user_message}],
)
reply = response.choices[0].message.content

# Streaming: add stream=True and iterate
response = await _get_client().chat.completions.create(..., stream=True)
async for chunk in response:
    token = chunk.choices[0].delta.content
    if token:
        yield token
```

Things to remember:
- The `messages` list is the whole conversation: one `system` message (instructions +
  context) followed by alternating `user`/`assistant` turns.
- The client is created lazily so a missing key doesn't crash at import — it fails only
  when you actually call the LLM (which is exactly the bug we hit; see §8).
- Groq is OpenAI-**compatible**, so the same `openai` SDK works by swapping `base_url`.

---

## 8. Pattern: how to connect to the database (ChromaDB)

ChromaDB is an embedded vector database — no separate server, it persists to a folder.

```python
import chromadb
from pathlib import Path

CHROMA_DIR = Path(__file__).parent.parent.parent / ".chroma"  # on-disk location
COLLECTION_NAME = "fbb-docs"

_client = None
def _get_client():
    global _client
    if _client is None:
        _client = chromadb.PersistentClient(path=str(CHROMA_DIR))  # opens/creates the store
    return _client

# Read path — fails if the collection was never created:
collection = _get_client().get_collection(COLLECTION_NAME)

# Write path — create it if missing, with cosine similarity:
collection = _get_client().get_or_create_collection(
    name=COLLECTION_NAME, metadata={"hnsw:space": "cosine"},
)

# Store vectors (ids must be unique; metadata carries the source filename):
collection.add(documents=texts, embeddings=vectors,
               metadatas=[{"source": name}], ids=["name::chunk_0"])

# Search (returns the k nearest chunks):
results = collection.query(query_embeddings=[vector], n_results=5,
                           include=["documents", "metadatas"])
```

Wrapper rule: keep *all* ChromaDB calls inside `vector_store.py`. The rest of the app
speaks in plain dicts (`{"text": ..., "source": ...}`), not database objects. This is the
**adapter pattern** — it isolates the dependency so it's swappable and testable.

---

## 9. Pattern: how to handle errors

Three layers, each with a job:

1. **Boundary validation (routes).** Reject bad input early with a *specific* status:
   ```python
   if not filename.lower().endswith(SUPPORTED_EXTENSIONS):
       raise HTTPException(status_code=400, detail="Unsupported file type.")
   if len(raw) > MAX_UPLOAD_BYTES:
       raise HTTPException(status_code=413, detail="File exceeds the 10 MB limit.")
   ```

2. **Domain errors (services).** Raise *meaningful* custom exceptions, catch them at the
   route and map to the right HTTP code:
   ```python
   class UnsupportedDocumentError(ValueError): ...
   class EmptyDocumentError(ValueError): ...
   # route:
   except (UnsupportedDocumentError, EmptyDocumentError) as exc:
       raise HTTPException(status_code=400, detail=str(exc))
   ```

3. **Catch-all (routes).** Anything unexpected: **log the full traceback** for you, but
   return a **generic** message to the user (never leak internals):
   ```python
   except Exception:
       logger.exception("Document upload failed for %s", filename)  # full detail in logs
       raise HTTPException(status_code=500, detail="Failed to index the document.")
   ```

Status codes to remember: `400` bad input · `401` bad/missing credentials · `413` too large ·
`404` not found · `500` our fault. Rule of thumb: **specific, helpful message when it's the
caller's fault; generic message when it's ours** (so we don't expose stack traces or secrets).

---

## 10. The chunking decision (a design detail worth understanding)

Documents are split into **~300-word chunks with 50-word overlap** before embedding.
- **Why chunk at all?** Embeddings capture meaning best for focused passages. Embedding a
  whole 500-word doc as one vector blurs many topics together and retrieves poorly.
- **Why overlap?** So a sentence sitting on a chunk boundary isn't cut in half and stripped
  of context. The 50 shared words keep boundary ideas intact in both chunks.

These constants live in [app/services/ingestion.py](app/services/ingestion.py)
(`CHUNK_SIZE`, `CHUNK_OVERLAP`) and are mirrored in [scripts/ingest.py](scripts/ingest.py).
If you change them, **re-ingest** so stored chunks match.

---

## 11. Environment & gotchas (the corporate-network realities)

- **TLS / `truststore`.** This machine sits behind a network that intercepts HTTPS. Without
  help, downloading the embedding model fails with `SSL: CERTIFICATE_VERIFY_FAILED`.
  `truststore.inject_into_ssl()` (in [main.py](main.py) and [scripts/ingest.py](scripts/ingest.py))
  makes Python trust the **Windows certificate store**, where IT installed the corporate CA.
- **`.env` is read once at startup.** Changing `GROQ_API_KEY` requires a **server restart** —
  editing the file alone does nothing to a running process (a real trap we hit).
- **The model caches after first download** (`~/.cache/huggingface`), so later runs are offline-fast.
- **PATH refresh (this machine).** New terminals may need:
  `$env:Path = [System.Environment]::GetEnvironmentVariable('Path','User') + ';' + [System.Environment]::GetEnvironmentVariable('Path','Machine')`
- **Python isn't on PATH globally.** Use the venv interpreter: `.venv\Scripts\python.exe`.

---

## 12. How to run it (quick reference)

```powershell
# 1. Populate the knowledge base (after editing docs/knowledge-base/)
.venv\Scripts\python.exe scripts\ingest.py

# 2. Start the backend (keep it running while using the UI)
.venv\Scripts\python.exe -m uvicorn main:app --reload

# 3. Start the frontend (separate terminal)
cd frontend; npm run dev

# 4. Run the tests
.venv\Scripts\python.exe -m pytest -q
```

- Backend: http://localhost:8000  · interactive API docs: http://localhost:8000/docs
- Frontend: http://localhost:5173

---

## 13. A bug-hunting playbook for this repo

When something breaks, work the pipeline in order and read the **server terminal** — the
`logger.exception(...)` calls print the real traceback there.

| Symptom | Most likely layer | Where to look |
|---|---|---|
| Browser "Failed to fetch" | Backend not running / CORS | Is uvicorn up? CORS in [main.py](main.py) |
| Upload/chat `500`, log shows `SSL: CERTIFICATE_VERIFY_FAILED` | Embedder can't download model | `truststore` wiring (§11) |
| Chat `500` "Missing credentials" | No API key loaded | `.env` exists? `GROQ_API_KEY` set? |
| Chat `500` "Invalid API Key" (401) | Key rejected by Groq | Regenerate key, **restart** server (§11) |
| Answer is always "I don't have information..." | Retrieval returns nothing | Did `ingest.py` run? Is `.chroma/` populated? |
| Wrong/irrelevant answers | Embedding mismatch | Same model for ingest & query? Re-ingest |
| Upload "no readable text" (400) | PDF has no text layer | Scanned PDF; needs OCR (not supported) |

General method: **reproduce → read the traceback → isolate the layer → test that layer
directly** (e.g., hit Groq with a script, or call `vector_store.query` in a REPL) → fix →
verify with a test. This is exactly how the current setup issues were diagnosed.

---

## 14. Glossary

- **RAG** — Retrieval-Augmented Generation: ground the LLM in retrieved docs.
- **Embedding** — a list of numbers representing text meaning (here, 384 floats).
- **Vector database** — stores embeddings and finds nearest ones (ChromaDB).
- **Cosine similarity** — closeness measure between two vectors (angle-based).
- **Chunk** — a small slice of a document that gets its own embedding.
- **SSE** — Server-Sent Events: one-way server→client streaming over HTTP.
- **Lazy singleton** — create an expensive object once, on first use, then reuse.
- **CORS** — browser rule that lets one origin (the UI) call another (the API).
- **Pydantic model** — a typed schema FastAPI uses to validate and document data.
```
