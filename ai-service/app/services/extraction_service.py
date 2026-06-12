"""Orquestación del flujo de extracción (sin lógica de IA propia):

    prompt_builder → provider → post_processor → persistencia

Registra prompt_version y model en cada fila para trazabilidad (data_model.md).
"""
import time
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.post_processor import process_extraction
from app.ai.prompt_builder import build_extraction_prompt
from app.ai.providers.base import LLMProvider
from app.ai.vector_store import get_vector_store
from app.db.models.extraction import Extraction
from app.repositories.extraction_repository import ExtractionRepository
from app.repositories.user_repository import UserRepository
from app.schemas.extraction import (
    ExtractionMetadata,
    ExtractResponse,
    TokenUsage,
)
from app.services.document_service import DocumentService
from app.services.indexing_service import IndexingService
from app.services.system_user import ensure_system_user_id


class ExtractionService:
    def __init__(
        self,
        db: AsyncSession,
        provider: LLMProvider,
        document_service: DocumentService | None = None,
    ) -> None:
        self.db = db
        self.provider = provider
        self.extractions = ExtractionRepository(db)
        self.users = UserRepository(db)
        self.documents = document_service or DocumentService(
            db, IndexingService(get_vector_store())
        )

    async def extract(
        self,
        content: str,
        schema_hint: str | None = None,
        user_id: UUID | None = None,
        document_id: UUID | None = None,
    ) -> ExtractResponse:
        # 1. prompt construction
        prompt = build_extraction_prompt(content, schema_hint)

        # 2. model invocation (con un reintento si la salida no valida el schema)
        start = time.perf_counter()
        result = await self.provider.extract(prompt)
        try:
            extraction, warnings = process_extraction(result.data, content)
        except ValidationError:
            result = await self.provider.extract(prompt)
            extraction, warnings = process_extraction(result.data, content)
        latency_ms = int((time.perf_counter() - start) * 1000)

        # 4. persistencia (trazabilidad: prompt_version + model) + indexación RAG
        doc_id = await self._resolve_document(content, user_id, document_id)
        await self.extractions.add(
            Extraction(
                document_id=doc_id,
                result=extraction.model_dump(),
                warnings=warnings,
                prompt_version=prompt.version,
                model=result.model,
            )
        )
        await self.db.commit()

        return ExtractResponse(
            document_id=doc_id,
            extraction=extraction,
            warnings=warnings,
            metadata=ExtractionMetadata(
                model=result.model,
                prompt_version=prompt.version,
                tokens=TokenUsage(input=result.tokens_in, output=result.tokens_out),
                latency_ms=latency_ms,
            ),
        )

    async def _resolve_document(
        self, content: str, user_id: UUID | None, document_id: UUID | None
    ) -> UUID:
        """document_id explícito > documento nuevo del usuario (indexado) > sistema (dev).

        Al crear un documento nuevo se chunkea/indexa su contenido (DocumentService).
        Si se pasa document_id existente, se asume ya indexado y no se re-indexa.
        """
        if document_id is not None:
            return document_id
        owner_id = user_id or await ensure_system_user_id(self.users)
        document = await self.documents.create_and_index(owner_id, content)
        return document.id
