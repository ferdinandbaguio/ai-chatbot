from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app.models.chat import ChatRequest, ChatResponse
from app.services.rag import get_rag_reply, stream_rag_reply

router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    try:
        reply, conversation_id, sources = await get_rag_reply(
            message=request.message,
            conversation_id=request.conversation_id,
        )
        return ChatResponse(reply=reply, conversation_id=conversation_id, sources=sources)
    except Exception as e:
        import logging
        logging.getLogger(__name__).exception("Chat request failed")
        raise HTTPException(status_code=500, detail="An internal error occurred. Please try again.")


@router.post("/chat/stream")
async def chat_stream(request: ChatRequest):
    """
    Streaming version of /chat. Returns tokens via Server-Sent Events (SSE).

    Clients read the stream line by line. Each 'data: ...' line is one event:
      - {"type": "token", "token": "..."}  for each LLM token
      - {"type": "done",  "conversation_id": "...", "sources": [...]}  when finished
    """
    return StreamingResponse(
        stream_rag_reply(
            message=request.message,
            conversation_id=request.conversation_id,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # Prevents nginx from buffering the stream
        },
    )

