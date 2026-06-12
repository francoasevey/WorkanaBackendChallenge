"""Embeddings LangChain deterministas para correr sin keys (VECTOR_STORE=mock).

Implementa la interfaz `Embeddings` de LangChain con *hashing trick* léxico: cada token
se mapea a un índice (con signo) del vector. Textos que comparten palabras → vectores con
índices solapados → mayor coseno. Esto preserva la groundedness demostrable con mock
(pregunta sin palabras del doc → score bajo). Determinista y normalizado.
"""
import hashlib
import math
import re

from langchain_core.embeddings import Embeddings

_TOKEN_RE = re.compile(r"\w+", re.UNICODE)


class HashingEmbeddings(Embeddings):
    def __init__(self, dim: int = 768) -> None:
        self.dim = dim

    def _embed(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        for token in _TOKEN_RE.findall(text.lower()):
            h = int(hashlib.sha256(token.encode()).hexdigest(), 16)
            idx = h % self.dim
            sign = 1.0 if (h >> 8) % 2 == 0 else -1.0
            vec[idx] += sign
        norm = math.sqrt(sum(v * v for v in vec))
        return [v / norm for v in vec] if norm else vec

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)
