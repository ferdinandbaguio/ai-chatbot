from dotenv import load_dotenv
load_dotenv()  # must be before any imports that read env vars

# Use the OS certificate store for TLS so model/tokenizer downloads work behind
# corporate networks that intercept HTTPS (avoids SSL: CERTIFICATE_VERIFY_FAILED).
try:
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routes.chat import router as chat_router
from app.routes.documents import router as documents_router

app = FastAPI(
    title="FBB Knowledge Hub",
    description="AI Assistant for Developer Support powered by RAG over the FBB knowledge base.",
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
app.include_router(documents_router, prefix="/api/v1", tags=["documents"])


@app.get("/health")
def health_check():
    return {"status": "ok"}

