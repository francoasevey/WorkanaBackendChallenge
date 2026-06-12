"""Chat models LangChain para la generación del RAG, seleccionables por LLM_PROVIDER.

El mock es un BaseChatModel fake que deriva la respuesta del contexto recuperado (presente
en el mensaje humano del prompt), preservando la groundedness sin keys: si el contexto está
vacío responde con baja confianza; si no, cita el primer fragmento.
"""
from functools import lru_cache
from typing import Any, Optional

from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from app.core.config import settings

_NO_CONTEXT = "(no se recuperó contexto relevante)"
_LOW_CONFIDENCE = (
    "No tengo suficiente información en el documento para responder eso con certeza."
)


def _derive_answer(human_message: str) -> str:
    if _NO_CONTEXT in human_message:
        return _LOW_CONFIDENCE
    try:
        inner = human_message.split("<context>", 1)[1].split("</context>", 1)[0].strip()
    except IndexError:
        return _LOW_CONFIDENCE
    first = inner.split("\n\n")[0]
    if "] " in first[:8]:  # quita el prefijo "[i] "
        first = first[first.find("] ") + 2 :]
    return f"Según el documento: {first.strip()[:240]}"


class MockGroundedChatModel(BaseChatModel):
    """Modelo fake determinista (LLM_PROVIDER=mock)."""

    @property
    def _llm_type(self) -> str:
        return "mock-grounded-chat"

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: Optional[list[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> ChatResult:
        human = messages[-1].content if messages else ""
        answer = _derive_answer(human if isinstance(human, str) else str(human))
        message = AIMessage(
            content=answer,
            usage_metadata={"input_tokens": 0, "output_tokens": 0, "total_tokens": 0},
            response_metadata={"model_name": "mock-chat-v1"},
        )
        return ChatResult(generations=[ChatGeneration(message=message)])


@lru_cache(maxsize=1)
def get_chat_model() -> BaseChatModel:
    provider = settings.llm_provider.lower()
    if provider == "mock":
        return MockGroundedChatModel()
    if provider == "claude":
        from langchain_anthropic import ChatAnthropic

        return ChatAnthropic(
            model="claude-sonnet-4-6", api_key=settings.anthropic_api_key, max_tokens=1024
        )
    if provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            model="gemini-2.5-flash", google_api_key=settings.gemini_api_key
        )
    raise ValueError(f"LLM_PROVIDER desconocido: {settings.llm_provider!r}")
