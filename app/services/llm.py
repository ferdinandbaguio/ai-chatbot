import os
import uuid
from openai import AsyncOpenAI
from app.models.chat import ChatMessage

client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# In-memory conversation store (replace with Redis/DB for production)
conversations: dict[str, list[ChatMessage]] = {}


async def get_chat_reply(
    message: str,
    system_prompt: str,
    conversation_id: str | None,
) -> tuple[str, str]:
    """Send a message to the LLM and return (reply, conversation_id)."""
    if not conversation_id:
        conversation_id = str(uuid.uuid4())

    history = conversations.setdefault(conversation_id, [])
    history.append(ChatMessage(role="user", content=message))

    messages = [{"role": "system", "content": system_prompt}] + [
        {"role": m.role, "content": m.content} for m in history
    ]

    response = await client.chat.completions.create(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        messages=messages,
    )

    reply = response.choices[0].message.content
    history.append(ChatMessage(role="assistant", content=reply))

    return reply, conversation_id
