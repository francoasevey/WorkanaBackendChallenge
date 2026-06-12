"""Pipeline de indexación RAG: chunking (LangChain) → vector store LangChain.

El store embebe internamente (mismas embeddings que usa el retrieval), por lo que
indexación y consulta quedan consistentes. Nada de Pinecone/embeddings hardcodeado acá.
"""
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.ai.vector_store.store import RagStore
from app.core.config import settings


class IndexingService:
    def __init__(self, store: RagStore) -> None:
        self.store = store
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap,
        )

    async def index_document(self, namespace: str, content: str) -> int:
        """Chunkea el contenido y lo indexa en el namespace. Devuelve N chunks indexados."""
        chunks = self.splitter.split_text(content or "")
        if not chunks:
            return 0
        return await self.store.aindex(namespace, chunks)
