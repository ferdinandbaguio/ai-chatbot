from pydantic import BaseModel


class DocumentSummary(BaseModel):
    source: str
    chunks: int


class UploadResponse(BaseModel):
    source: str
    chunks: int
    message: str


class DocumentListResponse(BaseModel):
    documents: list[DocumentSummary] = []


class DeleteResponse(BaseModel):
    source: str
    message: str
