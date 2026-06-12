from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # LLM
    llm_provider: str = "mock"          # claude | gemini | mock
    anthropic_api_key: str = ""
    gemini_api_key: str = ""

    # Vector store (RAG)
    vector_store: str = "mock"          # mock | pinecone
    pinecone_api_key: str = ""
    pinecone_index: str = "ai-doc-intelligence"

    # Embeddings / chunking
    embedding_dim: int = 768            # gemini-embedding-001 truncado (MRL) a 768 = dim del índice
    chunk_size: int = 500
    chunk_overlap: int = 50

    # RAG retrieval — el umbral de groundedness depende del ESPACIO de embeddings:
    # el hashing léxico del mock deja el score de texto no relacionado ~0, mientras que
    # las embeddings semánticas (Gemini, cosine) tienen un piso ~0.5 incluso para texto
    # ajeno. Un único umbral no sirve para ambos; se elige según el backend.
    rag_top_k: int = 4
    rag_min_score: float = 0.1          # mock (hashing léxico): piso ~0
    # Calibrado con 11 preguntas (6 con soporte / 5 sin) sobre docs reales (Gemini+Pinecone):
    # con-soporte 0.705–0.752, sin-soporte 0.471–0.559 (gap 0.147). 0.63 = punto medio de
    # ambas poblaciones → margen balanceado ~0.07 a cada lado (vs 0.105/0.041 con 0.6).
    rag_min_score_semantic: float = 0.63  # embeddings semánticas (cosine): piso ~0.5

    # Database
    database_url: str = "postgresql://postgres:postgres@postgres:5432/ai_docs"

    @property
    def effective_rag_min_score(self) -> float:
        """Umbral de relevancia acorde al espacio de embeddings del backend activo."""
        if self.vector_store.lower() == "pinecone":
            return self.rag_min_score_semantic
        return self.rag_min_score


settings = Settings()
