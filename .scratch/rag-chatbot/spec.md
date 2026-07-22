Status: ready-for-agent

# Spec: RAG Chatbot â€” FBB Knowledge Base Assistant

## Problem Statement

A new developer lands on FBB's docs site and has a question: "How do I configure a rolling deployment with health checks?" The docs exist â€” buried across three pages â€” but the developer doesn't know where to look. They either open a support ticket or give up. FBB has no way to surface the right answer at the moment it's needed.

## Solution

An AI assistant embedded in FBB's developer portal that answers questions by reading the actual product documentation. It retrieves the most relevant passages from FBB's knowledge base, feeds them into a language model as grounding context, and returns a precise, cited answer. It never fabricates â€” if the answer isn't in the docs, it says so.

## User Stories

1. As a developer onboarding to FBB, I want to ask a natural-language question and get a direct answer, so that I don't have to hunt through multiple doc pages.
2. As a developer, I want the assistant to cite which document its answer came from, so that I can verify the information and read further.
3. As a developer, I want the assistant to admit when it doesn't know something, so that I don't act on a hallucinated answer.
4. As a developer, I want my conversation history to persist across turns in a session, so that I can ask follow-up questions without repeating context.
5. As a developer, I want the assistant to answer questions about pipeline configuration, so that I can set up my CI/CD workflows correctly.
6. As a developer, I want the assistant to answer questions about pricing and limits, so that I can choose the right plan for my team.
7. As a developer, I want the assistant to answer questions about troubleshooting errors, so that I can unblock myself without opening a support ticket.
8. As a developer, I want the assistant to answer questions about the FBB API, so that I can integrate FBB into my own tooling.
9. As an FBB team member, I want to update the knowledge base by editing Markdown files, so that the assistant stays current without a redeployment.
10. As an FBB team member, I want to re-index the knowledge base with a single command, so that doc updates are reflected immediately in the assistant.
11. As a developer, I want the assistant to handle vague questions gracefully, so that I don't need to phrase things precisely to get useful answers.
12. As a developer, I want the API to return a `conversation_id`, so that my client can send follow-up messages in the same session.

## Implementation Decisions

### Architecture: Retrieval-Augmented Generation (RAG)

The system has two distinct pipelines:

**Ingestion pipeline** (run once, or on doc update):
1. Load Markdown files from `docs/knowledge-base/`
2. Chunk each document into overlapping passages (~300 tokens, 50-token overlap)
3. Embed each chunk using `sentence-transformers` (`all-MiniLM-L6-v2`) â€” free, runs locally
4. Store chunk text + embedding + source metadata in ChromaDB (persistent, local)

**Query pipeline** (runs on every chat request):
1. Embed the user's query using the same model
2. Retrieve the top-5 most semantically similar chunks from ChromaDB
3. Inject retrieved chunks into the system prompt as grounding context
4. Call Gemini 2.0 Flash (via OpenAI-compatible API) with the augmented prompt
5. Return the answer and the source document names

### Stack

| Concern | Tool | Rationale |
|---|---|---|
| API | FastAPI (existing) | Already in place |
| Vector store | ChromaDB | Free, local, zero-infra, Python-native |
| Embeddings | `sentence-transformers` `all-MiniLM-L6-v2` | Free, no API key, runs on CPU |
| LLM | Gemini 2.0 Flash | Free tier, OpenAI-compatible API shape |
| Doc parsing | `pypdf` + raw Markdown read | Handles both formats, no external service |

### New modules

- `app/services/embedder.py` â€” loads the sentence-transformer model, exposes an `embed(texts)` function
- `app/services/vector_store.py` â€” wraps ChromaDB: `add_documents()`, `query(text, k)`
- `app/services/rag.py` â€” orchestrates query pipeline: embed â†’ retrieve â†’ build prompt â†’ call LLM
- `scripts/ingest.py` â€” standalone script to run the ingestion pipeline

### Modified modules

- `app/services/llm.py` â€” already updated to use Gemini; no further changes needed for RAG (the augmented prompt is built in `rag.py` before calling it)
- `app/routes/chat.py` â€” updated to call `rag.get_rag_reply()` instead of `llm.get_chat_reply()` directly

### Knowledge base

Fictional FBB DevTool SaaS docs live in `docs/knowledge-base/`. Initial set:
- `quickstart.md` â€” first pipeline in 5 minutes
- `pipeline-config.md` â€” full YAML reference
- `deployments.md` â€” rolling, blue/green, canary strategies
- `troubleshooting.md` â€” common errors and fixes
- `pricing.md` â€” plans, limits, overages
- `api-reference.md` â€” REST endpoints, auth, rate limits

### System prompt contract

The RAG system prompt follows this structure:
```
You are FBB's support assistant. Answer the user's question using ONLY
the context below. If the answer is not in the context, say:
"I don't have information about that in the FBB docs."

Context:
[retrieved chunks with source labels]
```

### ChromaDB persistence

ChromaDB data is stored at `.chroma/` (gitignored). Running `scripts/ingest.py` populates it. The query pipeline assumes the store is already populated.

### No auth for MVP

Authentication is out of scope. The API is open. A future milestone will add API key auth.

### No streaming for MVP

Responses are returned in full. Streaming is a follow-on milestone.

## Testing Decisions

- Tests live in `tests/`
- The primary test seam is `app/services/rag.py` â€” specifically the function that takes a query and returns (answer, sources). This is the highest seam that covers both retrieval and generation without going through HTTP.
- A good test: given a pre-populated ChromaDB with known chunks, `get_rag_reply("how do I do a rolling deployment?")` returns an answer that references the deployments doc. This tests retrieval + prompt injection together.
- A secondary seam: `app/services/vector_store.py` â€” `add_documents()` followed by `query()` should return the most relevant chunk. This tests retrieval in isolation.
- Do NOT test: chunk size arithmetic, embedding vector values, internal ChromaDB calls. Test behaviour, not implementation.
- No HTTP-layer tests for now â€” the route is a thin wrapper and adds no logic.

## Out of Scope

- User authentication / API keys
- Streaming responses
- User-uploaded documents per session
- UI / frontend
- Reranking (cross-encoder) â€” can be added as a later milestone
- Evaluation harness (will be Milestone 4 or later)
- Database-backed conversation history (in-memory is fine for now)
- Multi-tenancy / per-user knowledge bases

## Further Notes

This is a learning project targeting an AI Engineer portfolio. Each milestone should be buildable in isolation with a clear commit. The Gemini free tier is used throughout; the system must work with zero paid API calls except the LLM generation step.

The fictional company "FBB" is a CI/CD and deployment automation platform. Doc tone is technical, written for software engineers.

