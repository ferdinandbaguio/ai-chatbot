from fastapi import APIRouter, HTTPException
from app.models.chat import ChatRequest, ChatResponse
from app.services.llm import get_chat_reply

router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    try:
        reply, conversation_id = await get_chat_reply(
            message=request.message,
            system_prompt=request.system_prompt,
            conversation_id=request.conversation_id,
        )
        return ChatResponse(reply=reply, conversation_id=conversation_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
