from functools import lru_cache

from langchain_core.embeddings import Embeddings

from app.ai.embeddings.mock import HashingEmbeddings
from app.core.config import settings


@lru_cache(maxsize=1)
def get_embeddings() -> Embeddings:
    """Embeddings LangChain según VECTOR_STORE: hashing léxico (mock, sin keys) o
    Gemini gemini-embedding-001 (real). Mismo objeto usado por indexación y retrieval.

    `output_dimensionality` se fija a `embedding_dim` (768) porque gemini-embedding-001
    devuelve 3072 dims por defecto; el índice de Pinecone es de 768, así que se trunca
    (MRL) para que coincida exactamente con la dimensión del índice. Métrica cosine →
    no requiere normalización extra."""
    backend = settings.vector_store.lower()
    if backend == "mock":
        return HashingEmbeddings(settings.embedding_dim)
    if backend == "pinecone":
        from langchain_google_genai import GoogleGenerativeAIEmbeddings

        return GoogleGenerativeAIEmbeddings(
            model="models/gemini-embedding-001",
            google_api_key=settings.gemini_api_key,
            output_dimensionality=settings.embedding_dim,
        )
    raise ValueError(f"VECTOR_STORE desconocido: {settings.vector_store!r}")
