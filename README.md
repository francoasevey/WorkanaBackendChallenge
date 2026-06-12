# AI Document Intelligence — Backend

Servicio backend de un sistema asistido por IA: el usuario envía texto o documentos, el sistema **extrae datos estructurados** y permite **hacer preguntas en lenguaje natural** sobre ese contenido (RAG). Cubre la Parte 1 (backend AI-first), Parte 2 (data & reliability) y Parte 3 (infraestructura) del challenge.

> Este repo es la **documentación principal** del sistema. El frontend (React) vive en un repo separado — ver [Cómo correr](#cómo-correr).

---

## Visión general

El sistema resuelve el caso de uso *"extraer datos estructurados de texto libre"* más un flujo de Q&A sobre el contenido subido:

1. **Submit** — el usuario sube texto o un documento.
2. **Structured output** — el `ai-service` extrae campos estructurados validados (tool calling + Pydantic).
3. **Interact** — el usuario pregunta sobre el contenido; un flujo RAG recupera los fragmentos relevantes y responde.

La capa de IA está tratada como un componente de producción: falible, con costo y con latencia. El diseño gira en torno a eso (validación, fallback, control de costos, observabilidad).

---

## Arquitectura end-to-end

```
[React SPA]  ──HTTP──>  [gateway · Node.js]  ──REST──>  [ai-service · Python/FastAPI]
   (repo front)            REST API, JWT,                  prompt construction,
                           orquestación, proxy             model invocation,
                                                           post-processing, RAG
                                  │                               │
                                  └──> [PostgreSQL] <─────────────┘
                                       (estado, auditoría)
                                                         [Pinecone] (vector store, RAG)
                                                         [LLM: Claude / Gemini / Mock]
```

### ¿Por qué dos servicios (Node + Python)?

Decisión consciente, no accidental:

- **Node.js** como capa de API porque el challenge lo pide explícitamente (*"Use Node.js (preferred)"*). Hace REST, auth JWT, orquestación y proxy hacia la capa de IA. Sin lógica de IA adentro.
- **Python/FastAPI** como `ai-service` porque es el lenguaje natural de la capa de IA (Pydantic para structured output, ecosistema de RAG/LangChain maduro).
- **Contrato REST limpio** entre ambos: el gateway no conoce detalles de la IA; consume un endpoint bien definido. Sin estado compartido ni acoplamiento oculto.

El trade-off (mayor complejidad operativa que un servicio único) se asume a cambio de cumplir el requisito de Node y poner cada lenguaje donde rinde. La alternativa de servicio único en Python está documentada en [`docs/decisions.md`](docs/decisions.md).

---

## Decisiones técnicas clave

Una línea cada una; el razonamiento completo y las alternativas descartadas están en [`docs/decisions.md`](docs/decisions.md).

- **Node.js (gateway)** — requerido por el challenge; capa de API/orquestación liviana.
- **Python/FastAPI (ai-service)** — lenguaje natural de la IA; structured output con Pydantic.
- **PostgreSQL** — el dominio es relacional (usuario → documentos → extracciones → conversaciones) con necesidad de auditoría y queries variables.
- **Pinecone** — vector store del flujo RAG; alternativa `pgvector` evaluada y descartada por escala/JD.
- **LangChain** — orquestación del pipeline RAG (chunking, embeddings, retrieval).
- **Provider abstraction (Strategy)** — Claude / Gemini / Mock intercambiables por configuración.

---

## AI pipeline (resumen)

Detalle completo en [`docs/ai_design.md`](docs/ai_design.md).

- **Extracción** — separación estricta *prompt construction → model invocation → post-processing*. La salida se fuerza a un schema Pydantic vía tool calling; el post-procesamiento valida y marca extracciones dudosas (warnings heurísticos).
- **RAG** — chunking → embeddings → indexado en Pinecone → recuperación por similitud → respuesta anclada al contexto recuperado.
- **Providers** — interfaz `LLMProvider` con `ClaudeProvider`, `GeminiProvider` y `MockProvider` (este último permite correr sin API key). Prompt versioning por configuración.

---

## Trade-offs principales

- **Híbrido Node+Python** vs servicio único: cumple el requisito de Node y separa responsabilidades, a costo de complejidad operativa.
- **Pinecone** vs `pgvector`: vector store dedicado y alineado con la JD, a costo de una pieza de infra extra (una sola DB hubiera bastado para este volumen).
- **Terraform definido, no aplicado**: la infra está descrita pero no desplegada en una cuenta AWS real (ver limitaciones).
- **Modelo barato por defecto, caro como fallback**: prioriza costo sobre máxima calidad para extracción simple.

---

## Known limitations

Lo que quedó deliberadamente fuera del alcance y por qué (el challenge espera ~6–10 h):

- **Deploy real en AWS** — la infra está definida en Terraform pero no aplicada en una cuenta; lo prioritario fue el diseño y el `docker-compose` local.
- **Sistema de evaluación** — no se construye; el challenge pide explicarlo, no implementarlo. La estrategia está en [`docs/ai_design.md`](docs/ai_design.md).
- **Tests** — acotados a la lógica crítica (extracción, providers), no cobertura exhaustiva.
- **Auth** — JWT básico; sin refresh tokens ni OAuth2 completo.
- **Multi-tenancy** — fuera de alcance; el modelo asume un único tenant.
- **Rate limiting** — implementación básica a nivel app; el diseño de producción (cola + backoff) está documentado, no completo.

---

## Bonus

| Bonus | Estado | Detalle |
|---|---|---|
| Vector store + RAG | ✅ Implementado | LangChain orquesta retrieval + generación (LCEL); `PineconeVectorStore` real / `InMemoryVectorStore` mock. Verificado E2E con los **tres** backends de generación: **mock** (16 tests) y **dos providers reales** — **Gemini** (`gemini-2.5-flash` + embeddings `gemini-embedding-001` + Pinecone, incl. retrieval multi-chunk; requirió los fixes de integración previos) y **Claude** (`claude-sonnet-4-6`, sin fixes — modelo ya vigente) |
| Tool / function calling | ✅ Implementado | Extracción con `tool_choice` forzado contra schema Pydantic (núcleo del structured output) |
| Cost estimation (1k/10k/100k) | ✅ Documentado | Metodología + **precios reales (jun-2026)** + cálculo por operación y por volumen en `docs/ai_design.md` |
| Streaming token-by-token | 📐 Diseñado, no implementado | Fuera de scope por tiempo; diseño de integración (SSE provider→gateway→EventSource, citas al cierre) en `docs/ai_design.md` §Streaming (diseño) |
| Background async (SQS + workers) | 📐 Diseñado, no implementado | Para picos / rate limits del proveedor; descrito en `docs/architecture.md` |

---

## Cómo correr

Requisitos: Docker + Docker Compose.

```bash
# 1. Clonar el repo y copiar las variables de entorno
cp .env.example .env
# completar: ANTHROPIC_API_KEY (o GEMINI_API_KEY), PINECONE_API_KEY,
#            DATABASE_URL, JWT_SECRET, LLM_PROVIDER (claude | gemini | mock)

# 2. Levantar gateway + ai-service + Postgres
docker-compose up --build
```

Eso es todo: las **migraciones de la base corren solas** al arrancar el `ai-service` (espera a que Postgres esté healthy, aplica `alembic upgrade head` y recién ahí levanta el server). No hace falta ningún paso manual.

- Gateway (API): `http://localhost:8080`
- AI service: `http://localhost:8000`
- Para correr **sin ninguna API key**: `LLM_PROVIDER=mock`

**Frontend**: el repo React se levanta por separado — ver su README. Apuntar su variable de endpoint al gateway (`http://localhost:8080`).

Setup detallado, variables y manejo de secrets en [`docs/runbook.md`](docs/runbook.md).

---

## Documentación

| Documento | Contenido |
|---|---|
| [`docs/architecture.md`](docs/architecture.md) | Sistema end-to-end, contrato Node↔Python, scaling y constraints de workloads de IA, observabilidad |
| [`docs/ai_design.md`](docs/ai_design.md) | RAG, prompts, prompt versioning, provider abstraction, prompt injection, costos y rate limits, evaluación & reliability |
| [`docs/decisions.md`](docs/decisions.md) | Justificación de cada decisión y alternativas consideradas y descartadas |
| [`docs/data_model.md`](docs/data_model.md) | Esquema, relaciones, qué se persiste vs qué no, retención, PII, logging, auditoría |
| [`docs/runbook.md`](docs/runbook.md) | Setup, env vars, deploy, dónde viven las API keys y cómo se rotan |
