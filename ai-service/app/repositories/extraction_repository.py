from uuid import UUID

from sqlalchemy import select

from app.db.models.extraction import Extraction
from app.repositories.base import BaseRepository


class ExtractionRepository(BaseRepository[Extraction]):
    model = Extraction

    async def list_by_document(self, document_id: UUID) -> list[Extraction]:
        result = await self.db.execute(
            select(Extraction).where(Extraction.document_id == document_id)
        )
        return list(result.scalars().all())
