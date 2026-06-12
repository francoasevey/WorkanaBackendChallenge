"""Integración de endpoints (FastAPI + DB + mock). Cubre el flujo extract → chat end-to-end
y un par de bordes. No re-testea lo unitario; valida el cableado y la persistencia."""
import uuid

from sqlalchemy import select

from app.db.models.extraction import Extraction
from app.db.models.message import Message

_CONTENT = (
    "Invoice from Acme Corp to John Doe for consulting services. "
    "The total amount is 1250 USD. Issued on 2026-01-15, due 2026-02-15."
)


async def test_extract_returns_document_id_and_persists(client, session):
    resp = await client.post("/extract", json={"content": _CONTENT})
    assert resp.status_code == 200
    body = resp.json()

    # fix aditivo: el contrato ahora incluye document_id
    assert "document_id" in body
    assert body["extraction"]["document_type"]
    assert body["metadata"]["model"] == "mock-extractor-v1"
    assert body["metadata"]["prompt_version"] == "v1"

    # persistencia real de la extracción
    doc_id = uuid.UUID(body["document_id"])
    rows = (
        await session.execute(select(Extraction).where(Extraction.document_id == doc_id))
    ).scalars().all()
    assert len(rows) == 1
    assert rows[0].model == "mock-extractor-v1"


async def test_extract_then_chat_flow(client, session):
    extract = await client.post("/extract", json={"content": _CONTENT})
    document_id = extract.json()["document_id"]

    chat = await client.post(
        "/chat",
        json={
            "document_id": document_id,
            "question": "What is the total amount of the invoice from Acme Corp?",
        },
    )
    assert chat.status_code == 200
    body = chat.json()
    assert body["answer"]
    assert body["sources"], "una pregunta con soporte debe traer sources"
    assert body["sources"][0]["score"] >= 0.1
    assert body["metadata"]["model"] == "mock-chat-v1"

    # persistió la conversación: pregunta + respuesta
    msgs = (
        await session.execute(
            select(Message).join(Message.conversation).where(
                Message.role.in_(["user", "assistant"])
            )
        )
    ).scalars().all()
    assert any(m.role == "assistant" and m.sources for m in msgs)


async def test_chat_unsupported_question_low_confidence(client):
    extract = await client.post("/extract", json={"content": _CONTENT})
    document_id = extract.json()["document_id"]

    chat = await client.post(
        "/chat",
        json={"document_id": document_id, "question": "Describe arctic penguin migration patterns"},
    )
    assert chat.status_code == 200
    body = chat.json()
    assert body["sources"] == []
    assert "No tengo suficiente información" in body["answer"]


async def test_extract_empty_content_rejected(client):
    resp = await client.post("/extract", json={"content": ""})
    assert resp.status_code == 422  # min_length=1 en el schema


async def test_chat_nonexistent_document_returns_404(client):
    resp = await client.post(
        "/chat",
        json={"document_id": str(uuid.uuid4()), "question": "anything?"},
    )
    assert resp.status_code == 404
