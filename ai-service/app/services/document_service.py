"""Creación de documentos + indexación RAG. La indexación es best-effort: si falla,
se loguea y se continúa, para no romper el flujo de extracción (requisito Bloque 3a).
"""
import logging
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.document import Document
from app.repositories.document_repository import DocumentRepository
from app.services.indexing_service import IndexingService

logger = logging.getLogger(__name__)


class DocumentService:
    def __init__(self, db: AsyncSession, indexer: IndexingService) -> None:
        self.repo = DocumentRepository(db)
        self.indexer = indexer

    async def create_and_index(
        self, user_id: UUID, content: str, source: str = "inline"
    ) -> Document:
        document = await self.repo.add(
            Document(user_id=user_id, source=source, status="processed")
        )
        # Namespace por documento (aísla el contexto de RAG, architecture.md).
        try:
            n = await self.indexer.index_document(str(document.id), content)
            logger.info("Indexados %d chunks para el documento %s", n, document.id)
        except Exception as exc:  # noqa: BLE001 — best-effort, no debe romper /extract
            logger.warning("Falló la indexación del documento %s: %s", document.id, exc)
        return document
