from app.ai.prompt_builder import ExtractionPrompt
from app.ai.providers.base import LLMProvider, ProviderResult

# Ejemplo fijo y VÁLIDO contra el schema ExtractionData. Permite correr el flujo
# completo (y los tests) sin ninguna API key — LLM_PROVIDER=mock.
_FIXTURE = {
    "document_type": "invoice",
    "summary": "Factura de Acme Corp a John Doe por servicios de consultoría.",
    "entities": [
        {"name": "Acme Corp", "type": "organization"},
        {"name": "John Doe", "type": "person"},
    ],
    "key_dates": [
        {"label": "issue_date", "value": "2026-01-15"},
        {"label": "due_date", "value": "2026-02-15"},
    ],
    "amounts": [
        {"label": "subtotal", "value": 1000.0, "currency": "USD"},
        {"label": "total", "value": 1250.0, "currency": "USD"},
    ],
}


class MockProvider(LLMProvider):
    """Respuestas fijas para desarrollo local y tests (no requiere API key)."""

    async def extract(self, prompt: ExtractionPrompt) -> ProviderResult:
        return ProviderResult(
            data=dict(_FIXTURE),
            model="mock-extractor-v1",
            tokens_in=0,
            tokens_out=0,
        )
