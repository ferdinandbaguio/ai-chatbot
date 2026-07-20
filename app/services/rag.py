"""
RAG service — the query pipeline.

This is the heart of the system. It orchestrates:
  1. Embed the user's query
  2. Retrieve the most relevant chunks
  3. Build a grounded system prompt
  4. Call the LLM and return the answer with sources

The chat route calls this instead of calling llm.py directly.
"""

from app.services import embedder, vector_store
from app.services.llm import get_chat_reply

SYSTEM_PROMPT_TEMPLATE = """\
You are Orion's support assistant. Answer the user's question using ONLY \
the context passages below.

If the answer is not covered by the context, respond with exactly:
"I don't have information about that in the Orion docs."

Do not speculate or use knowledge outside the provided context.
Cite the source document name(s) at the end of your answer in brackets, \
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
    chunks = vector_store.query(message, query_embedding, k=5)

    # Step 3: build grounded system prompt
    context = _build_context(chunks)
    system_prompt = SYSTEM_PROMPT_TEMPLATE.format(context=context)

    # Step 4: call the LLM (conversation history is managed inside get_chat_reply)
    reply, conversation_id = await get_chat_reply(
        message=message,
        system_prompt=system_prompt,
        conversation_id=conversation_id,
    )

    # Deduplicate sources for the response metadata
    sources = list(dict.fromkeys(chunk["source"] for chunk in chunks))

    return reply, conversation_id, sources
