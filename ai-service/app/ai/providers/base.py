"""Etapa 2 del pipeline: model invocation.

El provider SOLO invoca el modelo: recibe un prompt ya construido y devuelve la salida
cruda + metadata de la invocación. No construye prompts ni valida/normaliza la salida
(eso es prompt_builder y post_processor). Strategy intercambiable por LLM_PROVIDER.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from app.ai.prompt_builder import ExtractionPrompt


@dataclass
class ProviderResult:
    """Salida cruda del modelo + metadata de la invocación."""

    data: dict[str, Any]
    model: str
    tokens_in: int
    tokens_out: int


class LLMProvider(ABC):
    @abstractmethod
    async def extract(self, prompt: "ExtractionPrompt") -> ProviderResult:
        """Invoca el modelo forzando la salida al schema del prompt (tool calling).

        Nota: la generación del RAG (chat) NO pasa por esta abstracción; el RAG se orquesta
        con LangChain (ver app/ai/rag/). Acá vive solo la extracción con tool calling directo.
        """
