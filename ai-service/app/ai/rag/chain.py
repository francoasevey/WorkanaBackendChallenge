"""Chain LCEL del RAG: prompt (desde chat_v1.yaml) | chat model.

Devuelve el AIMessage (no se aplica StrOutputParser) para conservar usage_metadata y
model en la respuesta — el contrato de /chat expone tokens y model en metadata.
El system prompt versionado mantiene las reglas de groundedness.
"""
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from langchain_core.language_models import BaseChatModel
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import Runnable

PROMPTS_DIR = Path(__file__).resolve().parents[2] / "prompts"

_HUMAN_TEMPLATE = (
    "<context>\n{context}\n</context>\n\n<question>\n{question}\n</question>"
)


@lru_cache(maxsize=4)
def _load_template(name: str) -> dict[str, Any]:
    with (PROMPTS_DIR / f"{name}.yaml").open(encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def build_chat_chain(chat_model: BaseChatModel, version: str = "v1") -> tuple[Runnable, str]:
    tpl = _load_template(f"chat_{version}")
    prompt = ChatPromptTemplate.from_messages(
        [("system", tpl["system"]), ("human", _HUMAN_TEMPLATE)]
    )
    return prompt | chat_model, tpl["version"]
