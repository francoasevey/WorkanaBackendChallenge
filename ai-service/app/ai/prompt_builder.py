"""Prompt construction de la EXTRACCIÓN (tool calling directo).

Arma el prompt con SEPARACIÓN instrucción/datos: el system prompt (fijo, versionado)
define la tarea; el contenido del usuario entra como un bloque de datos delimitado,
nunca como instrucciones. Primera defensa contra prompt injection (ver ai_design.md).

El prompt del RAG vive aparte: se construye con ChatPromptTemplate de LangChain en
app/ai/rag/chain.py (a partir de chat_v1.yaml).
"""
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from app.schemas.extraction import ExtractionData

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"


@dataclass(frozen=True)
class ExtractionPrompt:
    """Output de esta etapa. El provider lo consume tal cual, sin reconstruirlo."""

    system: str
    data_block: str
    tool_name: str
    tool_description: str
    tool_schema: dict[str, Any]
    version: str


@lru_cache(maxsize=8)
def _load_template(name: str) -> dict[str, Any]:
    path = PROMPTS_DIR / f"{name}.yaml"
    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def build_extraction_prompt(content: str, schema_hint: str | None = None, version: str = "v1") -> ExtractionPrompt:
    tpl = _load_template(f"extraction_{version}")

    data_block = f"<document>\n{content}\n</document>"
    if schema_hint:
        data_block += f"\n\n<schema_hint>\n{schema_hint}\n</schema_hint>"

    return ExtractionPrompt(
        system=tpl["system"],
        data_block=data_block,
        tool_name=tpl["tool_name"],
        tool_description=tpl["tool_description"],
        tool_schema=ExtractionData.model_json_schema(),
        version=tpl["version"],
    )
