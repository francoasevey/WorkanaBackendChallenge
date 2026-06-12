"""Vector stores LangChain, usados de forma consistente por indexación y retrieval.

Un wrapper fino (`RagStore`) unifica la asimetría de namespace entre backends —
InMemoryVectorStore aísla por filtro de metadata; Pinecone por namespace nativo — y
expone búsqueda CON score (similarity_search_with_score) para poblar `sources`.
El embedding y la similitud los hace LangChain; el wrapper solo adapta el namespace.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

from app.core.config import settings


@dataclass
class ScoredChunk:
    id: str
    score: float
    text: str


class RagStore(ABC):
    @abstractmethod
    async def aindex(self, namespace: str, chunks: list[str]) -> int: ...

    @abstractmethod
    async def asearch(self, namespace: str, query: str, k: int) -> list[ScoredChunk]: ...


class InMemoryRagStore(RagStore):
    """Mock sin keys: un único InMemoryVectorStore aislado por metadata['namespace']."""

    def __init__(self, embeddings: Embeddings) -> None:
        from langchain_core.vectorstores import InMemoryVectorStore

        self._vs = InMemoryVectorStore(embedding=embeddings)

    async def aindex(self, namespace: str, chunks: list[str]) -> int:
        docs = [
            Document(
                page_content=chunk,
                metadata={"namespace": namespace, "seq": i, "document_id": namespace},
            )
            for i, chunk in enumerate(chunks)
        ]
        ids = [f"{namespace}:{i}" for i in range(len(chunks))]
        await self._vs.aadd_documents(docs, ids=ids)
        return len(docs)

    async def asearch(self, namespace: str, query: str, k: int) -> list[ScoredChunk]:
        results = await self._vs.asimilarity_search_with_score(
            query, k=k, filter=lambda d: d.metadata.get("namespace") == namespace
        )
        return [
            ScoredChunk(id=doc.id, score=float(score), text=doc.page_content)
            for doc, score in results
        ]


class PineconeRagStore(RagStore):
    """Real: PineconeVectorStore con namespace nativo por documento."""

    def __init__(self, embeddings: Embeddings) -> None:
        from langchain_pinecone import PineconeVectorStore
        from pinecone import Pinecone

        index = Pinecone(api_key=settings.pinecone_api_key).Index(settings.pinecone_index)
        self._vs = PineconeVectorStore(index=index, embedding=embeddings)

    async def aindex(self, namespace: str, chunks: list[str]) -> int:
        ids = [f"{namespace}:{i}" for i in range(len(chunks))]
        metadatas = [
            {"namespace": namespace, "seq": i, "document_id": namespace, "text": chunk}
            for i, chunk in enumerate(chunks)
        ]
        await self._vs.aadd_texts(chunks, metadatas=metadatas, ids=ids, namespace=namespace)
        return len(chunks)

    async def asearch(self, namespace: str, query: str, k: int) -> list[ScoredChunk]:
        results = await self._vs.asimilarity_search_with_score(
            query, k=k, namespace=namespace
        )
        return [
            ScoredChunk(
                id=doc.id or doc.metadata.get("seq", ""),
                score=float(score),
                text=doc.page_content,
            )
            for doc, score in results
        ]
