"""Modelos ORM. Importarlos aquí los registra en Base.metadata (Alembic, create_all)."""

from app.db.models.user import User
from app.db.models.document import Document
from app.db.models.extraction import Extraction
from app.db.models.conversation import Conversation
from app.db.models.message import Message

__all__ = ["User", "Document", "Extraction", "Conversation", "Message"]
