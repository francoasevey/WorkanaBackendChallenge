from uuid import UUID

from sqlalchemy import select

from app.db.models.conversation import Conversation
from app.repositories.base import BaseRepository


class ConversationRepository(BaseRepository[Conversation]):
    model = Conversation

    async def list_by_user(self, user_id: UUID) -> list[Conversation]:
        result = await self.db.execute(
            select(Conversation).where(Conversation.user_id == user_id)
        )
        return list(result.scalars().all())

    async def get_by_user_and_document(
        self, user_id: UUID, document_id: UUID
    ) -> Conversation | None:
        result = await self.db.execute(
            select(Conversation)
            .where(
                Conversation.user_id == user_id,
                Conversation.document_id == document_id,
            )
            .limit(1)
        )
        return result.scalar_one_or_none()
