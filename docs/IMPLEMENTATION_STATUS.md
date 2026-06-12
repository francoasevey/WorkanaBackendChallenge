# Implementation status — Backend

Seguimiento de tareas del backend (repo back: `gateway` Node + `ai-service` Python + `infra` Terraform). Se va marcando a medida que se completa.

**Leyenda:** `[ ]` pendiente · `[x]` hecho · prioridad `P0` (core, sí o sí) · `P1` (si el tiempo da) · `P2` (diseñado/opcional).

**Orden de ataque recomendado:** Bloque 0 → 1 → 2 (con esto el core P0 está completo) → 3 (RAG) → 4 (infra) → 6 (bonus) → 7 (pulido). La regla: **P0 impecable antes que cualquier bonus.**

---

## Bloque 0 — Setup & scaffolding · P0 · ~1.5 h

- [x] Estructura de carpetas del repo (`gateway/`, `ai-service/`, `infra/`, `docs/`)
- [x] `docker-compose.yml` (gateway + ai-service + postgres)
- [x] `.env.example` (todas las variables) + `.env` en `.gitignore`
- [x] Postgres levantando en compose + schema inicial / migrations (Alembic, `0001_initial`)
- [x] Documentación base (`README.md` + `docs/`)

---

## Bloque 1 — AI service core (Python/FastAPI) · P0 · ~6–8 h

Cubre el corazón del challenge: AI endpoint, separación de capas, provider switch, prompt versioning.

- [x] Scaffolding FastAPI (`main.py`, `core/config`, settings)
- [x] Modelos SQLAlchemy (`users`, `documents`, `extractions`, `conversations`, `messages`) — *1a*
- [x] Schemas Pydantic de entidad (`UserCreate/Out`, `DocumentOut`, `ExtractionOut`, etc.) — *1a* · el modelo del structured output de extracción va en 1b (con el prompt)
- [x] Repositorios (acceso a datos aislado: `BaseRepository` + uno por entidad) — *1a*
- [x] `db/session.py` (engine async, `AsyncSessionLocal`, `get_db`) + Alembic — *1a*
- [x] Structured output schema (`ExtractionData`: document_type, summary, entities, key_dates, amounts) — *1b*
- [x] Provider abstraction: interfaz `LLMProvider` (recibe prompt, devuelve `ProviderResult`) — *1b*
- [x] `MockProvider` (correr sin API key) — *1b*
- [x] `ClaudeProvider` (tool calling, `tool_choice` forzado) — *1b*
- [x] `GeminiProvider` (function calling, mode ANY) — *1b*
- [x] `prompt_builder` + prompts versionados (`prompts/extraction_v1.yaml`) — *1b*
- [x] Endpoint `POST /extract`: prompt construction → model invocation → post-processing — *1b*
- [x] `post_processor`: validación Pydantic + warnings heurísticos — *1b*
- [x] Persistencia de la extracción en Postgres (`ExtractionService` + repo, con trazabilidad) — *1b*

---

## Bloque 2 — Gateway (Node.js) · P0 · ~3–4 h

Capa de API que el challenge pide en Node. Delgada: borde + orquestación, sin lógica de IA.

- [x] Scaffolding REST API (Express: config, db `pg`, router, error handler)
- [x] Auth JWT (registro/login → token con `sub`=user_id, middleware `authenticateJWT`)
- [x] Validación de input (tipo y tamaño máximo de `content`)
- [x] Rate limiting básico (token bucket por usuario vía `express-rate-limit`)
- [x] Proxy `POST /api/extract` → ai-service `/extract` (pasa `user_id` del JWT, no del body)
- [x] Normalización de errores hacia el frontend (`{ error: { message } }`)
- [x] Seam resuelto: `/extract` recibe `user_id`; el `ExtractionService` ancla la extracción a un documento real del usuario (sistema solo como fallback dev)

**→ Con Bloque 0 + 1 + 2 el core P0 está completo y entregable.** *(verificado E2E con `LLM_PROVIDER=mock`)*

---

## Bloque 3 — RAG · P1 · ~3–5 h

Bonus de mayor señal (la JD lo nombra). Entra limpio sobre el core gracias a las costuras.

- [x] Vector store LangChain: `InMemoryVectorStore` (mock, sin keys) / `PineconeVectorStore` (real) — *3a→refactor*
- [x] Embeddings LangChain: `HashingEmbeddings` léxico (mock) / Gemini `gemini-embedding-001` (real, truncado a 768) — *3a→refactor*
- [x] Chunking LangChain (`RecursiveCharacterTextSplitter`); mismo store/embeddings en indexación y retrieval — *3a*
- [x] Selección por config `VECTOR_STORE=mock|pinecone` (default mock) — *3a*
- [x] Indexado al crear documento (namespace = document_id; best-effort, no rompe /extract) — *3a*
- [x] Retrieval vía LangChain (`similarity_search_with_score`) con umbral `rag_min_score` y `rag_top_k` — *3b→refactor*
- [x] Generación vía chain LCEL (`prompt` desde `chat_v1.yaml` `|` chat model); mock chat model fake (groundedness sin keys) — *3b→refactor*
- [x] Endpoint `POST /chat`: retrieval → generación anclada + `sources`; proxy `POST /api/chat` en el gateway — *3b*
- [x] Persistencia de `conversations` / `messages` (sources en jsonb del assistant) — *3b*

> Refactor: el RAG ahora lo **orquesta LangChain** (retrieval + generación LCEL), no solo el chunking. La extracción sigue con tool calling directo (ver `decisions.md` #4). Comportamiento E2E idéntico al previo (mismo `answer`/`sources`/`score` con mock).

---

## Bloque 4 — Containerization & Infra · P0 (Docker) / P2 (Terraform) · ~2–3 h

- [x] `Dockerfile` del gateway
- [x] `Dockerfile` del ai-service
- [x] Secrets handling: `.env.example` sin valores reales + Secrets Manager en Terraform (`JWT_SECRET`/DB password generados; nada en plano)
- [x] Terraform en `infra/` (VPC, ALBs, ECS Fargate, RDS, Secrets Manager, IAM mínimo) — *definición, no deploy* · `init`/`validate`/`plan` OK (plan: 55 add)

> Módulos: `vpc · security · alb · rds · secrets · ecs`. Gateway público + ai-service interno (ALB interno), ambos en subnets privadas. Validado con `terraform validate` + `plan` (sin apply). Detalle en [`../infra/README.md`](../infra/README.md).

---

## Bloque 5 — Documentación · hecha

- [x] `README.md` (back)
- [x] `docs/architecture.md`
- [x] `docs/ai_design.md`
- [x] `docs/decisions.md`
- [x] `docs/data_model.md`
- [x] `docs/runbook.md`
- [ ] Actualizar docs con detalles reales tras el desarrollo (env vars finales, comandos, precios en cost estimation, estado real de bonus)

---

## Bloque 6 — Bonus

- [ ] Tool/function calling → ya cubierto en la extracción (Bloque 1); marcar en README
- [ ] RAG/vector store → Bloque 3
- [ ] Cost estimation → tabla en `ai_design.md`; completar con precios vigentes · P1
- [ ] Streaming token-by-token · P2 (diseñado; implementar solo si sobra tiempo)
- [ ] Background async (SQS + workers) · P2 (diseñado en `architecture.md`)

---

## Bloque 7 — Testing & pulido final · P0 · ~2 h

- [x] Fix aditivo: `/extract` devuelve `document_id` (+ propagado por gateway; contrato actualizado en `architecture.md`)
- [x] Test estrella: groundedness del RAG (con soporte → sources sobre umbral; sin soporte → baja confianza + sources vacías)
- [x] Tests de `post_processor` (validación de schema + warnings heurísticos, sin falsos positivos)
- [x] Tests de providers/chat model mock (extract válido contra schema; chat derivado del contexto)
- [x] Tests de integración de endpoints (`/extract` → 200 + document_id + persistencia; `/chat` → 200 + sources)
- [x] Casos borde (content vacío → 422; documento inexistente → 404)
- [x] Suite verde con mock, sin API keys (**16 passed**)
- [ ] Actualizar la tabla de **bonus** del README al estado real de la entrega
- [ ] Checklist final: cada "Explain" del challenge tiene su hogar en docs ✓
- [x] Verificar que `LLM_PROVIDER=mock` permite correr todo sin API key

> Tests en `ai-service/tests/` (pytest + pytest-asyncio, `asyncio_mode=auto`). DB de test = Postgres del compose (engine NullPool + `get_db` override). Foco en comportamiento crítico, no coverage trivial.

---

## Cobertura del challenge (control rápido)

| Requisito del challenge | Bloque |
|---|---|
| REST API + AI endpoint | 1, 2 |
| Persistencia + JWT | 0, 1, 2 |
| Separación prompt/invocation/post-processing | 1 |
| Switch de providers + prompt versioning | 1 |
| Frontend (repo aparte) | — |
| Part 2.1 data flow / 2.2 eval | docs (5) |
| Part 3 infra / secrets / scaling | 4 + docs |
| Bonus | 6 |
