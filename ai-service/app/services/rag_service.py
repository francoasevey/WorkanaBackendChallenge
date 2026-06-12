"""Orquestación del flujo RAG (Q&A) vía LangChain, con capas bien delimitadas:

    retriever LangChain (similarity con score) → chain LCEL (prompt | chat model) → persistencia

Groundedness: solo los chunks con score >= umbral efectivo se pasan como contexto (el umbral
se adapta al espacio de embeddings del backend, ver config.effective_rag_min_score); si ninguno
supera el umbral, el chat model responde con baja confianza en vez de inventar (ai_design.md).
"""
import time
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.rag.chain import build_chat_chain
from app.ai.rag.chat_models import get_chat_model
from app.ai.vector_store import ScoredChunk, get_vector_store
from app.core.config import settings
from app.db.models.conversation import Conversation
from app.db.models.message import Message
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.document_repository import DocumentRepository
from app.repositories.message_repository import MessageRepository
from app.schemas.chat import ChatMetadata, ChatResponse, Source
from app.schemas.extraction import TokenUsage

_NO_CONTEXT = "(no se recuperó contexto relevante)"


def _format_context(chunks: list[ScoredChunk]) -> str:
    if not chunks:
        return _NO_CONTEXT
    return "\n\n".join(f"[{i}] {c.text}" for i, c in enumerate(chunks))


class RagService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.store = get_vector_store()
        self.chain, self.prompt_version = build_chat_chain(get_chat_model())
        self.documents = DocumentRepository(db)
        self.conversations = ConversationRepository(db)
        self.messages = MessageRepository(db)

    async def chat(
        self, document_id: UUID, question: str, user_id: UUID | None = None
    ) -> ChatResponse:
        owner_id = await self._authorize(document_id, user_id)

        # 1. retrieval (LangChain similarity_search_with_score) filtrado por umbral
        start = time.perf_counter()
        scored = await self.store.asearch(str(document_id), question, settings.rag_top_k)
        relevant = [s for s in scored if s.score >= settings.effective_rag_min_score]

        # 2. generación vía chain LCEL (prompt versionado | chat model)
        message = await self.chain.ainvoke(
            {"context": _format_context(relevant), "question": question}
        )
        latency_ms = int((time.perf_counter() - start) * 1000)

        answer = message.content if isinstance(message.content, str) else str(message.content)
        usage = message.usage_metadata or {}
        model = (
            message.response_metadata.get("model_name")
            or message.response_metadata.get("model")
            or "unknown"
        )
        sources = [Source(chunk_id=s.id, score=round(s.score, 4)) for s in relevant]

        # 3. persistencia (conversation + 2 messages)
        await self._persist(owner_id, document_id, question, answer, sources)

        return ChatResponse(
            answer=answer,
            sources=sources,
            metadata=ChatMetadata(
                model=model,
                prompt_version=self.prompt_version,
                tokens=TokenUsage(
                    input=usage.get("input_tokens", 0),
                    output=usage.get("output_tokens", 0),
                ),
                latency_ms=latency_ms,
            ),
        )

    async def _authorize(self, document_id: UUID, user_id: UUID | None) -> UUID:
        """El documento debe existir; si hay user_id, debe ser su dueño. Devuelve el owner."""
        document = await self.documents.get(document_id)
        if document is None:
            raise HTTPException(status_code=404, detail="Documento no encontrado")
        if user_id is not None and document.user_id != user_id:
            raise HTTPException(status_code=403, detail="El documento no pertenece al usuario")
        return user_id or document.user_id

    async def _persist(
        self,
        user_id: UUID,
        document_id: UUID,
        question: str,
        answer: str,
        sources: list[Source],
    ) -> None:
        conversation = await self.conversations.get_by_user_and_document(user_id, document_id)
        if conversation is None:
            conversation = await self.conversations.add(
                Conversation(user_id=user_id, document_id=document_id)
            )
        await self.messages.add(
            Message(conversation_id=conversation.id, role="user", content=question)
        )
        await self.messages.add(
            Message(
                conversation_id=conversation.id,
                role="assistant",
                content=answer,
                sources=[s.model_dump() for s in sources],
            )
        )
        await self.db.commit()
