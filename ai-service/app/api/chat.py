"""Endpoint POST /chat — contrato en architecture.md.

req:  { document_id, question }   (+ user_id provisto por el gateway)
res:  { answer, sources: [{chunk_id, score}], metadata: {model, prompt_version, tokens, latency_ms} }

La orquestación del RAG (retrieval + generación) la hace RagService vía LangChain.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.rag_service import RagService

router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
async def chat(
    payload: ChatRequest,
    db: AsyncSession = Depends(get_db),
) -> ChatResponse:
    service = RagService(db)
    return await service.chat(
        document_id=payload.document_id,
        question=payload.question,
        user_id=payload.user_id,
    )
