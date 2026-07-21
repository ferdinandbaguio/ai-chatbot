from __future__ import annotations

import os
import uuid
from collections.abc import AsyncIterator

from openai import AsyncOpenAI

from app.models.chat import ChatMessage

# Lazy client — initialized on first use so the module can be imported
# without env vars already loaded. Avoids import-time failures.
_client: AsyncOpenAI | None = None


def _get_client() -> AsyncOpenAI:
    global _client
    if _client is None:
        _client = AsyncOpenAI(
            api_key=os.getenv("GROQ_API_KEY"),
            base_url="https://api.groq.com/openai/v1",
        )
    return _client

# In-memory conversation store (replace with Redis/DB for production)
conversations: dict[str, list[ChatMessage]] = {}


def _prepare_messages(
    message: str,
    system_prompt: str,
    conversation_id: str,
) -> list[dict[str, str]]:
    """Append the user message to history and build the API messages list."""
    history = conversations.setdefault(conversation_id, [])
    history.append(ChatMessage(role="user", content=message))
    return [{"role": "system", "content": system_prompt}] + [
        {"role": m.role, "content": m.content} for m in history
    ]


async def get_chat_reply(
    message: str,
    system_prompt: str,
    conversation_id: str | None,
) -> tuple[str, str]:
    """Send a message to the LLM and return (reply, conversation_id)."""
    if not conversation_id:
        conversation_id = str(uuid.uuid4())
    messages = _prepare_messages(message, system_prompt, conversation_id)

    response = await _get_client().chat.completions.create(
        model=os.getenv("GROQ_MODEL", "llama-3.1-8b-instant"),
        messages=messages,
    )

    reply = response.choices[0].message.content
    conversations[conversation_id].append(ChatMessage(role="assistant", content=reply))

    return reply, conversation_id


async def stream_chat_reply(
    message: str,
    system_prompt: str,
    conversation_id: str,
) -> AsyncIterator[str]:
    """Stream tokens from the LLM one by one. conversation_id must be pre-generated."""
    messages = _prepare_messages(message, system_prompt, conversation_id)

    full_reply: list[str] = []
    response = await _get_client().chat.completions.create(
        model=os.getenv("GROQ_MODEL", "llama-3.1-8b-instant"),
        messages=messages,
        stream=True,
    )
    async for chunk in response:
        token = chunk.choices[0].delta.content
        if token:
            full_reply.append(token)
            yield token

    # Save the complete reply to history only after all tokens arrive
    conversations[conversation_id].append(ChatMessage(role="assistant", content="".join(full_reply)))
