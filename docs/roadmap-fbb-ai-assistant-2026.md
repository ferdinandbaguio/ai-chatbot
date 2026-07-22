# FBB AI Assistant: Purpose and Milestones (2026)

## Purpose (Revised)

Build a reliable developer-assistant chatbot for FBB that gives fast, grounded, and cited answers from FBB documentation, reduces support load, and continuously improves through evaluation and observability.

Success criteria:
- High answer grounding quality with source citations
- Low hallucination rate on out-of-scope questions
- Useful response latency for both first token and full answer
- Clear feedback loop from users to docs and retrieval quality

## Current State Snapshot

Implemented today:
- FastAPI API with chat and streaming chat endpoints
- RAG pipeline with embeddings and vector retrieval
- Conversation continuity via conversation id
- Source reporting and no-info fallback phrase
- React frontend with interactive chat UI

Gaps in docs and milestones:
- Some milestone text still says streaming is future work, but streaming is already implemented
- Tooling references are mixed across docs and should be normalized in one architecture source

## Milestone Roadmap (Latest Gen AI Tooling)

### Milestone 1: Foundation Hardening
Goal: Make the current system stable and measurable.
- Add structured tracing for every request (retrieval time, generation time, token count)
- Add request-level correlation id through API, RAG, and frontend
- Add smoke tests for chat and streaming endpoints
- Freeze prompt contract and no-info behavior in tests

Suggested tools:
- OpenTelemetry for traces and metrics
- Langfuse or Arize Phoenix for LLM and RAG observability
- pytest + snapshot tests for prompt and source behavior

### Milestone 2: Retrieval Quality Upgrade
Goal: Improve precision and grounding quality.
- Add hybrid retrieval (dense + keyword/BM25)
- Add reranking on top-k candidates
- Improve chunking strategy (semantic boundaries, heading-aware)
- Add metadata filters (doc type, product area, version)

Suggested tools:
- Chroma + BM25 layer or pgvector hybrid setup
- bge-reranker or Jina reranker
- LlamaIndex or custom retrieval orchestration

### Milestone 3: Evaluation Harness
Goal: Move from intuition to measurable quality.
- Build a golden Q/A dataset from real support questions
- Track retrieval metrics (Recall@k, MRR) and answer metrics (groundedness, correctness)
- Add regression gate in CI for RAG quality

Suggested tools:
- Ragas or DeepEval for evaluation runs
- LiteLLM to standardize model provider switching during eval

### Milestone 4: Agentic Assistance
Goal: Evolve from Q/A to task assistance.
- Add tool-use abilities: search docs, summarize pages, propose config patches
- Add constrained action plans with explicit approval checkpoints
- Add memory policy (session memory, no sensitive persistence by default)

Suggested tools:
- LangGraph or semantic-kernel style state graphs
- MCP-compatible tool contracts for extensibility

### Milestone 5: Safety and Governance
Goal: Make production-safe behavior explicit.
- Add prompt injection defenses for retrieved content
- Add policy checks for unsafe or unsupported requests
- Add PII redaction in logs and analytics
- Add rate limits and abuse protections

Suggested tools:
- Guardrails layer (custom or policy middleware)
- Pydantic schema validation for tool IO

### Milestone 6: Productization
Goal: Make this portfolio project deployment-ready.
- Add auth and tenant isolation
- Add admin dashboard for ingestion/eval/trace visibility
- Add one-click reindex pipeline on docs changes
- Add SLOs and alerting for latency and failure rates

Suggested tools:
- Managed Postgres + pgvector or production vector DB
- CI/CD hooks for ingest and eval jobs
- Grafana dashboards for API and model telemetry

## Suggested Naming Direction

Because FBB is your personal acronym, keep FBB as the brand anchor and use a role-based suffix.

Top 5 options:
1. FBB Nexus
2. FBB Assist
3. FBB Copilot
4. FBB Knowledge Ops
5. FBB DevGuide

Recommended primary name:
- FBB Nexus

Why this is strong:
- Short and memorable
- Fits both chatbot and future agentic workflows
- Sounds like a central intelligence hub, not just FAQ support

## Next Documentation Actions

1. Update README title/subtitle to chosen new name (for example, FBB Nexus)
2. Replace outdated milestone statements in .scratch/rag-chatbot/spec.md
3. Add a single architecture source of truth doc with current stack and roadmap links
4. Add a changelog note when major model/provider/tool changes happen
