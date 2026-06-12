# Arquitectura

Profundidad técnica del sistema. El overview de alto nivel está en el [README](../README.md); las justificaciones de cada elección en [`decisions.md`](decisions.md); el setup/deploy operativo en [`runbook.md`](runbook.md).

---

## Componentes

| Componente | Responsabilidad | Estado |
|---|---|---|
| `gateway` (Node.js) | REST API pública, auth JWT, validación de input, rate limiting básico, orquestación y proxy al ai-service | Stateless |
| `ai-service` (Python/FastAPI) | Prompt construction, model invocation, post-processing, RAG | Stateless |
| PostgreSQL | Estado de la aplicación y auditoría | Stateful |
| Pinecone | Vector store del flujo RAG | Externo |
| LLM provider | Claude / Gemini / Mock vía abstracción | Externo |

El estado vive solo en PostgreSQL y Pinecone. Tanto `gateway` como `ai-service` son stateless, lo que permite escalarlos horizontalmente sin coordinación.

---

## Flujos end-to-end

### Extracción de datos estructurados

```
Front ──POST /api/extract (JWT)──> gateway ──POST /extract──> ai-service
                                   valida JWT,                prompt_builder
                                   tamaño/tipo,               → provider (tool calling)
                                   rate limit                 → post_processor (Pydantic + warnings)
                                                              → persiste en Postgres
                                   <──── extraction ──────────┘
Front <──── extraction + warnings ─┘
```

### Q&A sobre el contenido (RAG)

```
Indexación (al subir): ai-service → chunking → embeddings → Pinecone (namespace por doc/usuario)

Consulta:
Front ──POST /api/chat (JWT)──> gateway ──POST /chat──> ai-service
                                                        embedding(pregunta)
                                                        → Pinecone retrieval (top-k)
                                                        → prompt con contexto recuperado
                                                        → provider → respuesta anclada
                               <──── answer + sources ──┘
```

La respuesta de RAG se ancla a los fragmentos recuperados; si el contexto no soporta la pregunta, el servicio devuelve una respuesta de baja confianza en lugar de inventar (ver [`ai_design.md`](ai_design.md)).

---

## Contrato Node ↔ Python

El `gateway` no conoce detalles de la IA: consume endpoints REST bien definidos del `ai-service`. No hay estado compartido ni dependencias cruzadas más allá de este contrato. Esto evita acoplamiento oculto y permite reemplazar o escalar cada lado de forma independiente.

`ai-service` expone:

```
POST /extract
  req:  { "content": "<texto o documento>", "schema_hint": "<opcional>" }
  res:  { "document_id": "uuid",   // el documento creado/indexado; el cliente lo usa para /chat
          "extraction": { ...campos validados... },
          "warnings":   [ "campo X vacío con datos numéricos presentes" ],
          "metadata":   { "model": "...", "prompt_version": "v1",
                          "tokens": { "in": 1234, "out": 210 }, "latency_ms": 840 } }

POST /chat
  req:  { "document_id": "uuid", "question": "..." }
  res:  { "answer": "...", "sources": [ { "chunk_id": "...", "score": 0.82 } ],
          "metadata": { ...igual que arriba... } }
```

El `gateway` agrega su propia capa: autenticación, validación de entrada y normalización de errores hacia el frontend. La comunicación es sincrónica para el caso interactivo; para cargas pesadas se delega a un flujo async (ver escalabilidad).

---

## Separación de responsabilidades

- **gateway**: todo lo que es *borde* — seguridad, validación, contratos hacia afuera. Nada de lógica de IA.
- **ai-service**: la separación que el challenge exige cae acá dentro — *prompt construction → model invocation → post-processing*, cada una en su módulo. La invocación al modelo está detrás de la abstracción de providers.
- **Persistencia**: aislada tras repositorios; ni el gateway ni la lógica de IA hablan SQL directamente.

---

## Escalabilidad

Los servicios son stateless → auto-scaling horizontal por métricas (CPU / requests en vuelo) detrás de un load balancer. PostgreSQL escala con réplicas de lectura si el reporting lo exige; Pinecone escala como servicio gestionado.

Pero el verdadero límite de escala **no es el compute**.

### Constraints específicos de workloads de IA

El cuello de botella de un sistema de IA es el **LLM**, no la API: rate limits del proveedor, costo por token y latencia variable e impredecible. Escalar réplicas del servicio no resuelve nada si el proveedor te limita a N requests por minuto. Por eso el diseño de escala apunta al LLM, no al contenedor:

- **Cargas en ráfaga → procesamiento async.** En lugar de llamar al LLM de forma sincrónica bajo un pico (lo que dispara errores 429 y timeouts), las solicitudes pesadas se encolan (SQS) y un pool de workers las consume a un ritmo controlado, por debajo del techo de rate limit del proveedor. El usuario recibe el resultado vía polling o webhook cuando está listo.
- **Backoff exponencial ante 429** + reintento, para absorber límites momentáneos.
- **Caching**: prompt caching para system prompts repetidos y caché de embeddings para contenido ya indexado, ambos reducen llamadas facturables.
- **Degradación graceful**: si el proveedor primario falla o satura, la abstracción permite caer a un proveedor secundario o encolar para reintento.
- **Modelo por tarea**: extracción simple con un modelo barato; el costo —no el compute— es la métrica que se optimiza primero.

El mensaje de diseño: se trata al LLM como un recurso caro, limitado y con latencia, y se protege con cola, límites y caché en lugar de bombardearlo con más réplicas.

---

## Deployment (target)

Contenedores stateless en **ECS Fargate** detrás de un ALB; **RDS PostgreSQL** gestionado; secrets en **AWS Secrets Manager** (detalle en [`runbook.md`](runbook.md)). El worker async corre como servicio Fargate o función Lambda consumiendo de SQS.

La comparación Fargate vs EKS vs Lambda y su trade-off está en [`decisions.md`](decisions.md). En resumen: Fargate evita la sobrecarga operativa de EKS y la latencia/cold-starts de Lambda para inferencia interactiva, reservando Lambda para el worker async.

---

## Observabilidad

- **Logging estructurado (JSON)** por request: `request_id`, `user_id`, `model`, `prompt_version`, `tokens_in/out`, `cost`, `latency_ms`, `status`. Nunca contenido crudo ni PII (ver [`data_model.md`](data_model.md)).
- **Métricas** de tokens, costo y latencia por endpoint y por modelo, para alertar ante desvíos de costo o degradación de latencia.
- **Trazabilidad**: cada output queda asociado a la versión de prompt y al modelo que lo generó, lo que habilita auditoría y detección de regresiones.
- **En producción**: observabilidad de LLM con herramientas dedicadas (p. ej. LangSmith / LangFuse) para trazas de cadenas RAG, calidad de respuestas y análisis de costo a nivel de ejecución.
