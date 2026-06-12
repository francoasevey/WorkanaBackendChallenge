from uuid import UUID

from sqlalchemy import select

from app.db.models.document import Document
from app.repositories.base import BaseRepository


class DocumentRepository(BaseRepository[Document]):
    model = Document

    async def list_by_user(self, user_id: UUID) -> list[Document]:
        result = await self.db.execute(
            select(Document).where(Document.user_id == user_id)
        )
        return list(result.scalars().all())
