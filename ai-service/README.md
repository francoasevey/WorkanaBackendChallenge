# AI Service

FastAPI service. Handles CV extraction and chat using pluggable AI providers (Claude, Gemini, Mock).

## Run locally

```bash
pip install -e .
uvicorn app.main:app --reload
```

## Endpoints

- `GET /health` — health check
- `POST /extract` — structured extraction (tool calling); devuelve `document_id`, `extraction`, `warnings`, `metadata`
- `POST /chat` — Q&A con RAG (LangChain); devuelve `answer`, `sources`, `metadata`

## Tests

Corren con `LLM_PROVIDER=mock` y `VECTOR_STORE=mock` (sin API keys). Requieren el Postgres
del compose levantado.

```bash
# Local (con dev deps): pip install -e ".[dev]" && pytest
# Vía Docker (sin instalar nada local; monta el código actual):
docker compose up -d postgres
docker compose run --rm -e PYTHONPATH=/app -v "$PWD/ai-service:/app" -w /app ai-service \
  sh -c "pip install -q pytest pytest-asyncio && pytest -q"
```
