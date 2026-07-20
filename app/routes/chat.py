from fastapi import APIRouter, HTTPException
from app.models.chat import ChatRequest, ChatResponse
from app.services.rag import get_rag_reply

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
