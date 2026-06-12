from typing import Any

from app.ai.prompt_builder import ExtractionPrompt
from app.ai.providers.base import LLMProvider, ProviderResult


class ClaudeProvider(LLMProvider):
    """Anthropic Claude con tool calling y tool_choice forzado.

    Forzar la herramienta obliga al modelo a devolver la estructura esperada en lugar
    de texto libre: reduce variabilidad y superficie de injection (ai_design.md).
    """

    DEFAULT_MODEL = "claude-sonnet-4-6"

    def __init__(self, api_key: str, model: str | None = None) -> None:
        self.api_key = api_key
        self.model = model or self.DEFAULT_MODEL

    async def extract(self, prompt: ExtractionPrompt) -> ProviderResult:
        from anthropic import AsyncAnthropic

        client = AsyncAnthropic(api_key=self.api_key)
        response = await client.messages.create(
            model=self.model,
            max_tokens=2048,
            system=prompt.system,
            tools=[
                {
                    "name": prompt.tool_name,
                    "description": prompt.tool_description,
                    "input_schema": prompt.tool_schema,
                }
            ],
            tool_choice={"type": "tool", "name": prompt.tool_name},
            messages=[{"role": "user", "content": prompt.data_block}],
        )

        data: dict[str, Any] = {}
        for block in response.content:
            if getattr(block, "type", None) == "tool_use":
                data = block.input  # type: ignore[assignment]
                break

        return ProviderResult(
            data=data,
            model=response.model,
            tokens_in=response.usage.input_tokens,
            tokens_out=response.usage.output_tokens,
        )
