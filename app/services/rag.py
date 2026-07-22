"""
RAG service â€” the query pipeline.

This is the heart of the system. It orchestrates:
  1. Embed the user's query
  2. Retrieve the most relevant chunks
  3. Build a grounded system prompt
  4. Call the LLM and return the answer with sources

The chat route calls this instead of calling llm.py directly.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator

from app.services import embedder, vector_store
from app.services.llm import get_chat_reply, stream_chat_reply

# The exact phrase the system prompt instructs the LLM to use when it cannot answer.
NO_INFO_PHRASE = "I don't have information about that in the FBB docs."


def _is_no_info_reply(text: str) -> bool:
    """Return True when the LLM used the no-information sentinel phrase."""
    return NO_INFO_PHRASE in text


def _filter_sources(reply: str, chunks: list[dict]) -> list[str]:
    """Return deduplicated source names, or empty list if the LLM couldn't answer."""
    if _is_no_info_reply(reply):
        return []
    return list(dict.fromkeys(chunk["source"] for chunk in chunks))

SYSTEM_PROMPT_TEMPLATE = """\
You are FBB's support assistant. Answer the user's question using the \
context passages below as your source of truth.

Guidance:
- If the context is relevant to the question, synthesize a helpful answer \
from it, even if the question asks for a definition or overview that is not \
worded exactly the same way in the context.
- Only if the context is clearly unrelated to the question, respond with \
exactly: "I don't have information about that in the FBB docs."
- Do not invent facts, numbers, or steps that are not supported by the context.
- Cite the source document name(s) at the end of your answer in brackets, \
e.g. [deployments.md].

Context:
---
{context}
---\
"""


def _build_context(chunks: list[dict]) -> str:
    """Format retrieved chunks into a readable context block."""
    parts = []
    for chunk in chunks:
        parts.append(f"[Source: {chunk['source']}]\n{chunk['text']}")
    return "\n\n".join(parts)


async def get_rag_reply(
    message: str,
    conversation_id: str | None,
) -> tuple[str, str, list[str]]:
    """
    Full RAG query pipeline.

    Returns (reply, conversation_id, sources).
    'sources' is a deduplicated list of source document names used.
    """
    # Step 1: embed the query
    query_embedding = embedder.embed(message)

    # Step 2: retrieve relevant chunks
    chunks = vector_store.query(query_embedding, k=5)

    # Step 3: build grounded system prompt
    context = _build_context(chunks)
    system_prompt = SYSTEM_PROMPT_TEMPLATE.format(context=context)

    # Step 4: call the LLM (conversation history is managed inside get_chat_reply)
    reply, conversation_id = await get_chat_reply(
        message=message,
        system_prompt=system_prompt,
        conversation_id=conversation_id,
    )

    sources = _filter_sources(reply, chunks)
    return reply, conversation_id, sources


async def stream_rag_reply(
    message: str,
    conversation_id: str | None,
) -> AsyncIterator[str]:
    """
    Streaming RAG pipeline. Yields SSE-formatted strings.

    Event format (each line is a separate SSE event):
      data: {"type": "token",  "token": "..."}       â€” one per LLM token
      data: {"type": "done",   "conversation_id": "...", "sources": [...]}  â€” final event
    """
    # Steps 1-3 are identical to get_rag_reply â€” embed, retrieve, build prompt
    query_embedding = embedder.embed(message)
    chunks = vector_store.query(query_embedding, k=5)
    context = _build_context(chunks)
    system_prompt = SYSTEM_PROMPT_TEMPLATE.format(context=context)

    # Pre-generate conversation_id so the client knows it from the start
    if not conversation_id:
        conversation_id = str(uuid.uuid4())

    # Stream tokens, collecting the full reply for source filtering
    full_reply: list[str] = []
    async for token in stream_chat_reply(
        message=message,
        system_prompt=system_prompt,
        conversation_id=conversation_id,
    ):
        full_reply.append(token)
        yield f"data: {json.dumps({'type': 'token', 'token': token})}\n\n"

    sources = _filter_sources("".join(full_reply), chunks)
    yield f"data: {json.dumps({'type': 'done', 'conversation_id': conversation_id, 'sources': sources})}\n\n"

