from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.extraction import TokenUsage


class ChatRequest(BaseModel):
    document_id: UUID
    question: str = Field(min_length=1, description="Pregunta sobre el documento")
    # Provisto por el gateway autenticado: dueño de la conversación.
    user_id: UUID | None = None


class Source(BaseModel):
    chunk_id: str
    score: float


class ChatMetadata(BaseModel):
    model: str
    prompt_version: str
    tokens: TokenUsage
    latency_ms: int


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]
    metadata: ChatMetadata
