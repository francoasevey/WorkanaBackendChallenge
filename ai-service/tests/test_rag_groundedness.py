"""Test estrella: groundedness del RAG con mock (sin keys).

Verifica el mecanismo completo de retrieval: indexar contenido y luego consultar.
- Pregunta con soporte léxico en el doc → el chunk supera el umbral rag_min_score.
- Pregunta sin soporte → ningún chunk supera el umbral → el contexto queda vacío,
  lo que lleva a la respuesta de baja confianza (no se inventa).
El MockEmbedder (hashing léxico) hace esta groundedness demostrable sin embeddings reales.
"""
from app.ai.rag.chain import build_chat_chain
from app.ai.rag.chat_models import get_chat_model
from app.ai.vector_store import get_vector_store
from app.core.config import settings

_DOC = (
    "The total amount of the invoice from Acme Corp to John Doe is 1250 USD, "
    "issued on 2026-01-15 for consulting services."
)


async def test_supported_question_retrieves_above_threshold():
    store = get_vector_store()
    namespace = "test-ground-supported"
    await store.aindex(namespace, [_DOC])

    matches = await store.asearch(
        namespace, "What is the total amount of the invoice from Acme Corp?", settings.rag_top_k
    )
    relevant = [m for m in matches if m.score >= settings.rag_min_score]
    assert relevant, "una pregunta con solapamiento léxico debe recuperar contexto"
    assert relevant[0].score >= settings.rag_min_score


async def test_unsupported_question_falls_below_threshold():
    store = get_vector_store()
    namespace = "test-ground-unsupported"
    await store.aindex(namespace, [_DOC])

    # Sin tokens compartidos con el doc (el hashing léxico incluye stopwords, así que la
    # pregunta evita "the/of/from..." que sí aparecen en _DOC).
    matches = await store.asearch(
        namespace, "arctic penguin migration weather snow", settings.rag_top_k
    )
    relevant = [m for m in matches if m.score >= settings.rag_min_score]
    assert relevant == [], "una pregunta sin solapamiento no debe superar el umbral"


async def test_full_groundedness_supported_vs_unsupported():
    store = get_vector_store()
    chain, _ = build_chat_chain(get_chat_model())
    namespace = "test-ground-full"
    await store.aindex(namespace, [_DOC])

    # con soporte → respuesta anclada
    matches = await store.asearch(namespace, "total amount Acme Corp invoice", settings.rag_top_k)
    relevant = [m for m in matches if m.score >= settings.rag_min_score]
    context = "\n\n".join(f"[{i}] {m.text}" for i, m in enumerate(relevant))
    msg = await chain.ainvoke({"context": context, "question": "total?"})
    assert "Según el documento" in msg.content and "1250" in msg.content

    # sin soporte → baja confianza
    none = await store.asearch(namespace, "arctic penguins weather", settings.rag_top_k)
    none_relevant = [m for m in none if m.score >= settings.rag_min_score]
    context2 = "\n\n".join(f"[{i}] {m.text}" for i, m in enumerate(none_relevant)) or "(no se recuperó contexto relevante)"
    msg2 = await chain.ainvoke({"context": context2, "question": "penguins?"})
    assert "No tengo suficiente información" in msg2.content
