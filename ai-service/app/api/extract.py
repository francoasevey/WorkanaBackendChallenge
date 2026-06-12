"""Endpoint POST /extract — contrato en architecture.md.

req:  { content, schema_hint? }
res:  { extraction, warnings, metadata: { model, prompt_version, tokens: {in, out}, latency_ms } }
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.providers import LLMProvider, get_provider
from app.db.session import get_db
from app.schemas.extraction import ExtractRequest, ExtractResponse
from app.services.extraction_service import ExtractionService

router = APIRouter(tags=["extraction"])


@router.post("/extract", response_model=ExtractResponse)
async def extract(
    payload: ExtractRequest,
    db: AsyncSession = Depends(get_db),
    provider: LLMProvider = Depends(get_provider),
) -> ExtractResponse:
    service = ExtractionService(db, provider)
    return await service.extract(
        content=payload.content,
        schema_hint=payload.schema_hint,
        user_id=payload.user_id,
        document_id=payload.document_id,
    )
