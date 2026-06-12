"""Providers/chat model en modo mock: deben permitir correr todo sin keys.
- MockProvider.extract devuelve una estructura que pasa el schema de extracción.
- El mock chat model deriva la respuesta del contexto (groundedness sin keys)."""
from app.ai.post_processor import process_extraction
from app.ai.prompt_builder import build_extraction_prompt
from app.ai.providers.mock import MockProvider
from app.ai.rag.chain import build_chat_chain
from app.ai.rag.chat_models import get_chat_model

_NO_CONTEXT = "(no se recuperó contexto relevante)"


async def test_mock_provider_extract_returns_valid_structure():
    provider = MockProvider()
    prompt = build_extraction_prompt("Invoice from Acme Corp, total 1250 USD")
    result = await provider.extract(prompt)

    # No revienta contra el schema → la salida del mock es estructuralmente válida.
    extraction, _ = process_extraction(result.data, "Invoice from Acme Corp")
    assert extraction.document_type
    assert result.model == "mock-extractor-v1"


async def test_mock_chat_model_grounds_answer_on_context():
    chain, version = build_chat_chain(get_chat_model())
    msg = await chain.ainvoke(
        {"context": "[0] El total de la factura es 1250 USD", "question": "¿Cuál es el total?"}
    )
    assert version == "v1"
    assert "Según el documento" in msg.content
    assert "1250" in msg.content


async def test_mock_chat_model_low_confidence_without_context():
    chain, _ = build_chat_chain(get_chat_model())
    msg = await chain.ainvoke({"context": _NO_CONTEXT, "question": "cualquier cosa"})
    assert "No tengo suficiente información" in msg.content
