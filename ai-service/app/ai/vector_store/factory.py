from functools import lru_cache

from app.ai.embeddings import get_embeddings
from app.ai.vector_store.store import InMemoryRagStore, PineconeRagStore, RagStore
from app.core.config import settings


@lru_cache(maxsize=1)
def get_vector_store() -> RagStore:
    """Selecciona el store por VECTOR_STORE. Cacheado: el InMemoryVectorStore debe ser
    singleton para persistir entre requests. Comparte embeddings con el retrieval."""
    backend = settings.vector_store.lower()
    embeddings = get_embeddings()
    if backend == "mock":
        return InMemoryRagStore(embeddings)
    if backend == "pinecone":
        return PineconeRagStore(embeddings)
    raise ValueError(f"VECTOR_STORE desconocido: {settings.vector_store!r}")
