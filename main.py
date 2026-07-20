from dotenv import load_dotenv
load_dotenv()  # must be before any imports that read env vars

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routes.chat import router as chat_router

app = FastAPI(
    title="Orion Support Assistant",
    description="RAG-powered chatbot for the Orion DevTool knowledge base.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,  # cannot combine credentials=True with wildcard origin
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat_router, prefix="/api/v1", tags=["chat"])


@app.get("/health")
def health_check():
    return {"status": "ok"}
