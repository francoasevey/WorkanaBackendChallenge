from typing import Any

from app.ai.prompt_builder import ExtractionPrompt
from app.ai.providers.base import LLMProvider, ProviderResult


def _to_gemini_schema(node: dict[str, Any], defs: dict[str, Any]) -> dict[str, Any]:
    """Adapta un JSON Schema de Pydantic v2 al subconjunto que acepta el `Schema` de
    Gemini (function calling). Pydantic emite `$defs`/`$ref` para modelos anidados y
    `anyOf` para `Optional[...]`; el proto de Gemini no los soporta. Acá se hace:

    - inline de `$ref` contra `$defs`,
    - `anyOf: [T, null]` (Optional) → T con `nullable=True`,
    - se descartan claves no soportadas (`title`, `default`, `additionalProperties`, …).

    El schema genérico de `prompt_builder` queda intacto (Claude sí acepta `$defs`); la
    adaptación es específica de este provider.
    """
    if "$ref" in node:
        ref_name = node["$ref"].split("/")[-1]
        node = defs.get(ref_name, {})

    if "anyOf" in node:
        variants = [v for v in node["anyOf"] if v.get("type") != "null"]
        nullable = any(v.get("type") == "null" for v in node["anyOf"])
        base = _to_gemini_schema(variants[0], defs) if variants else {}
        if nullable:
            base["nullable"] = True
        if "description" in node:
            base["description"] = node["description"]
        return base

    out: dict[str, Any] = {}
    node_type = node.get("type")
    if node_type:
        out["type"] = node_type
    for key in ("description", "enum"):
        if key in node:
            out[key] = node[key]

    if node_type == "object":
        out["properties"] = {
            name: _to_gemini_schema(sub, defs)
            for name, sub in node.get("properties", {}).items()
        }
        if node.get("required"):
            out["required"] = node["required"]
    elif node_type == "array" and "items" in node:
        out["items"] = _to_gemini_schema(node["items"], defs)

    return out


def _to_native(value: Any) -> Any:
    """Convierte recursivamente los contenedores proto-plus de la respuesta de Gemini
    (`MapComposite`/`RepeatedComposite`) a dict/list nativos, para que Pydantic pueda
    validar los campos anidados (entities, key_dates, amounts)."""
    if hasattr(value, "items"):
        return {k: _to_native(v) for k, v in value.items()}
    if not isinstance(value, (str, bytes)) and hasattr(value, "__iter__"):
        return [_to_native(v) for v in value]
    return value


class GeminiProvider(LLMProvider):
    """Google Gemini con function calling forzado (free tier para evaluar sin costo)."""

    DEFAULT_MODEL = "gemini-2.5-flash"

    def __init__(self, api_key: str, model: str | None = None) -> None:
        self.api_key = api_key
        self.model = model or self.DEFAULT_MODEL

    async def extract(self, prompt: ExtractionPrompt) -> ProviderResult:
        import google.generativeai as genai

        genai.configure(api_key=self.api_key)
        defs = prompt.tool_schema.get("$defs", {})
        parameters = _to_gemini_schema(prompt.tool_schema, defs)
        tool = {
            "function_declarations": [
                {
                    "name": prompt.tool_name,
                    "description": prompt.tool_description,
                    "parameters": parameters,
                }
            ]
        }
        model = genai.GenerativeModel(
            self.model,
            system_instruction=prompt.system,
            tools=[tool],
            tool_config={"function_calling_config": {"mode": "ANY"}},
        )
        response = await model.generate_content_async(prompt.data_block)

        data: dict[str, Any] = {}
        for part in response.candidates[0].content.parts:
            fn = getattr(part, "function_call", None)
            if fn is not None and getattr(fn, "name", ""):
                data = _to_native(fn.args)
                break

        usage = getattr(response, "usage_metadata", None)
        return ProviderResult(
            data=data,
            model=self.model,
            tokens_in=getattr(usage, "prompt_token_count", 0) if usage else 0,
            tokens_out=getattr(usage, "candidates_token_count", 0) if usage else 0,
        )
