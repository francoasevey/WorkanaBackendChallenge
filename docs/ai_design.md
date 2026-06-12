# Diseño de IA

Diseño interno de la capa de IA y razonamiento sobre seguridad, costo y confiabilidad. El flujo end-to-end y el contrato entre servicios están en [`architecture.md`](architecture.md); las justificaciones comparativas de herramientas, en [`decisions.md`](decisions.md).

---

## Organización del pipeline

La capa de IA vive en el `ai-service` y respeta la separación que el challenge exige explícitamente, cada etapa en su propio módulo:

```
prompt construction  →  model invocation  →  response post-processing
(prompt_builder)        (providers/)          (post_processor)
```

Ninguna etapa conoce las internas de las otras. El `prompt_builder` arma el input, el provider solo invoca el modelo, el `post_processor` valida y normaliza la salida. Esto mantiene cada responsabilidad aislada y testeable, y es lo que permite cambiar de modelo o de formato sin tocar el resto.

---

## Prompt construction y versioning

- **Separación instrucción/datos.** El contenido del usuario nunca se concatena dentro del system prompt. El system prompt define la tarea y es fijo; el contenido del usuario entra como un bloque de datos claramente delimitado. Es la primera defensa contra prompt injection (ver más abajo).
- **Versioning por configuración.** Los prompts viven en archivos versionados (`prompts/extraction_v1.yaml`), no hardcodeados en el código. Cada output registra qué versión de prompt lo generó, lo que habilita auditoría y detección de regresiones. Cambiar un prompt es publicar una nueva versión, no editar una cadena suelta.

---

## Provider abstraction (Strategy)

Una interfaz única, varias implementaciones intercambiables por configuración:

```
LLMProvider (interfaz)
 ├── ClaudeProvider   → tool calling robusto (tool_choice forzado)
 ├── GeminiProvider   → free tier, para que el evaluador pruebe sin pagar
 └── MockProvider     → respuestas fijas, permite correr la app y los tests sin API key
```

El resto del código depende de la abstracción `LLMProvider`, no de un proveedor concreto (Dependency Inversion). Agregar un proveedor nuevo es una clase nueva, sin tocar la lógica de extracción ni de RAG (Open/Closed). El proveedor activo se elige con la variable `LLM_PROVIDER`.

Detalle de confiabilidad del tool calling: con `tool_choice` forzado, el modelo queda obligado a devolver la estructura esperada en lugar de texto libre, lo que reduce la variabilidad de la salida y, de paso, la superficie de prompt injection.

---

## Extracción estructurada

1. El `prompt_builder` arma el prompt con el contenido del usuario como datos delimitados.
2. El provider invoca el modelo forzando la salida a un schema (tool calling).
3. El `post_processor` valida la respuesta contra un modelo **Pydantic**. Si no cumple el schema, se reintenta o se rechaza.
4. **Warnings heurísticos**: se detectan señales de extracción dudosa —por ejemplo, un campo relevante vacío cuando hay datos numéricos presentes en el texto— para distinguir un dato genuinamente ausente de un fallo de extracción. Estos warnings se devuelven junto con el resultado y se muestran al usuario.

---

## RAG

Pipeline orquestado con LangChain (justificación en [`decisions.md`](decisions.md)):

- **Indexación** (al subir contenido): chunking del texto → generación de embeddings → almacenamiento en Pinecone, con un namespace por documento/usuario para aislar el contexto.
- **Consulta**: embedding de la pregunta → búsqueda por similitud (top-k) en Pinecone → los fragmentos recuperados se pasan como contexto al modelo → respuesta anclada a ese contexto.

**Modelos reales (verificado E2E):**

- **Embeddings**: `gemini-embedding-001` **truncado a 768 dims** (`output_dimensionality`, Matryoshka/MRL). El modelo emite 3072 por defecto; se trunca a 768 para igualar exactamente la dimensión del índice Pinecone (Dense / **768** / cosine) — menos dimensión es menos storage y read units sin recrear el índice, y 768 conserva calidad de recuperación de sobra para este caso. En modo mock, hashing léxico (sin keys).
- **Generación**: `gemini-2.5-flash` vía chain LCEL (`prompt | chat model`). En modo mock, un chat model fake determinista. Indexación y retrieval usan **el mismo** embedder, así que ambos viven en el mismo espacio vectorial.

El vector store está detrás de una interfaz `VectorStore`, con `PineconeStore` como implementación y `PgVectorStore` documentado como alternativa, lo que permite migrar sin tocar la lógica de RAG.

### Groundedness y calibración del umbral

La respuesta se construye sobre los fragmentos recuperados que superan un umbral de score (`effective_rag_min_score`). Si ninguno lo supera, el servicio devuelve una respuesta de baja confianza explícita (sin fuentes) en lugar de inventar.

**Umbral por backend** — el umbral depende del *espacio de embeddings*, no es una constante:

| Backend | Embeddings | Umbral | Por qué |
|---|---|---|---|
| mock | hashing léxico | **0.1** | texto no relacionado → cosine ≈ 0; un piso bajo basta |
| real | `gemini-embedding-001` | **0.63** | en embeddings semánticos densos hasta una pregunta ajena puntúa ~0.5 (anisotropía del espacio), así que 0.1 no discrimina |

**Calibración del 0.63** — medida con 11 preguntas (6 con soporte / 5 sin) sobre 2 documentos reales (una factura corta y un contrato de 6 secciones):

| Población | Rango score top-1 | n |
|---|---|---|
| Con soporte | 0.705 – 0.752 | 6 |
| Sin soporte | 0.471 – 0.559 | 5 |

Las dos poblaciones no se solapan: **gap 0.147**, punto medio **0.632**. Se eligió **0.63** (≈ el punto medio) para que el margen quede balanceado ~0.07 a cada lado, en vez de pegado a una de las poblaciones. Es calibración sobre la separación observada, no ajuste a un caso puntual.

**Validación multi-chunk** — el contrato de 6 secciones produjo 6 vectores; el retrieval no solo pasa el filtro sino que **rankea la sección correcta #1**: p. ej. *"maximum aggregate liability cap"* trae la SECTION 5 (Limitation of Liability) en el puesto 1 con 0.739, contra 0.642 del siguiente chunk.

**Honestidad intelectual (límite de esta calibración).** El "ruido" medido fue temáticamente **ajeno** (pingüinos, helio, cricket sobre documentos legales/financieros): es el caso *fácil*. El caso difícil/adversarial es la pregunta **del mismo dominio sin respuesta en el documento** — comparte vocabulario con el texto y puntuaría más alto, achicando el gap real entre las poblaciones. Por eso 11 puntos sobre 2 docs es una calibración de **MVP, no una validación de producción**. En producción esto se haría con un set de evaluación adversarial y/o un mecanismo más robusto que un umbral absoluto: umbral *relativo* sobre el gap entre los top-k, reranking, o delegar el juicio de suficiencia del contexto al propio LLM.

---

## Streaming (diseño)

> Diseñado, **no implementado** en esta entrega. El `/chat` actual responde en una sola pieza (request/response). Así se integraría el token-by-token.

Tanto Anthropic como Gemini exponen generación en streaming. La ruta de extremo a extremo sería:

```
provider (stream de tokens) → ai-service (SSE) → gateway (passthrough SSE) → front (EventSource)
```

- **Provider**: usar la API de streaming del modelo (en LangChain, `chat_model.astream(...)`), que emite *chunks* de texto a medida que se generan.
- **ai-service**: exponer el `/chat` como **SSE** (`text/event-stream`) con una `StreamingResponse` de FastAPI, reenviando cada token como un evento.
- **gateway**: passthrough del stream (sin bufferizar) hacia el cliente, manteniendo la capa de auth/validación antes de abrir el stream.
- **front**: consumir con `EventSource` (o `fetch` + `ReadableStream`) y renderizar el texto incremental; el estado "thinking" del `LoadingState` se reemplaza por el texto que va llegando.

**Groundedness con streaming** — el detalle que lo hace no trivial: el *retrieval* y el filtro de umbral ocurren **antes** de generar, así que el texto se puede streamear token a token, pero las **`sources`/citas y el flag de baja confianza se adjuntan al cierre del stream** (un evento final con el payload de metadata), una vez resuelto el retrieval. Así la UI muestra la respuesta fluida sin comprometer la transparencia del respaldo: las fuentes aparecen cuando la respuesta termina, no inventadas a mitad de camino.

No se implementó por tiempo y porque el valor del challenge ya está cubierto por el contrato request/response; el camino de arriba es aditivo y no cambia la lógica de groundedness, solo la forma de entrega.

---

## Prompt injection y unsafe input

No existe una solución total contra prompt injection; el enfoque es **defensa en capas**, de la más efectiva a la de soporte:

1. **Separación instrucción/datos** — el contenido del usuario es data, nunca instrucciones; no entra al system prompt.
2. **Instrucción explícita** — el system prompt indica al modelo que ignore cualquier instrucción embebida en el contenido del usuario.
3. **Structured output como jaula** — al forzar la salida a un schema, un intento de "respondé otra cosa" choca contra la obligación de llenar la estructura.
4. **Validación de input** — límite de tamaño (corta costo y DoS), whitelist de tipos de archivo, sanitización de caracteres de control, rate limiting por usuario.
5. **Validación de output** — Pydantic rechaza lo que no cumple schema; los warnings heurísticos marcan respuestas sospechosas.
6. **Menor privilegio** — el modelo solo extrae o responde; no ejecuta acciones con efectos secundarios.

Esto es mitigación, no inmunidad, y se documenta como tal.

---

## Control de costos y rate limits en producción

**Costos**, por orden de impacto:

1. **Modelo por tarea** — modelo barato por defecto para extracción simple; modelo caro solo como fallback para casos que lo justifiquen. Es la palanca de costo principal.
2. **Prompt caching** — los system prompts repetidos no se re-facturan en cada request.
3. **Compresión de contexto** — pasar un resumen o estadísticas en lugar de datos crudos cuando la tarea lo permite.
4. **Límite de tokens por request** — un cap de input es un cap de costo por request.

**Rate limits**:

1. **Rate limiting propio** por usuario/clave (token bucket) en el gateway.
2. **Backoff exponencial** ante 429 del proveedor, con reintento.
3. **Cola async (SQS + workers)** para picos: encolar y procesar a ritmo controlado por debajo del techo del proveedor, en lugar de bombardearlo (detalle en [`architecture.md`](architecture.md)).
4. **Fallback de proveedor** vía la abstracción, ante caída o saturación del primario.
5. **Observabilidad de costo** — tokens y costo por request en logs estructurados, con alertas ante desvíos.

---

## Cost estimation (bonus)

Metodología: el costo lo domina el **LLM (generación)**, no la infraestructura. Los embeddings y el vector store son, en este flujo, despreciables frente a la generación.

```
costo_generación = tokens_in × precio_in + tokens_out × precio_out
```

### Precios de referencia (junio 2026)

> Verificados a **jun-2026**; sujetos a cambio — confirmar contra las páginas oficiales de Anthropic, Google y Pinecone antes de presupuestar.

**LLM — USD por millón de tokens (input / output):**

| Modelo | Input | Output |
|---|---|---|
| Claude Haiku 4.5 | $1 | $5 |
| Claude Sonnet 4.6 | $3 | $15 |
| Claude Opus 4.8 | $5 | $25 |
| Gemini 2.5 Flash | ~$0.30 | ~$2.50 |
| Gemini 2.5 Flash-Lite | ~$0.10 | ~$0.40 |

Palancas de costo sobre el input: **Batch API −50 %** (cargas async/bulk) y **prompt caching −90 %** sobre el input cacheado (el system prompt fijo que se repite en cada request).

**Embeddings** (`gemini-embedding-001`): ~**$0.00004 por 1.000 caracteres**. Despreciable frente a la generación.

**Vector store** (Pinecone serverless): **$4 / millón write units**, **$16 / millón read units**, **$0.33 / GB-mes**. Free *Starter*: 2 GB, 2M WU/mes, 1M RU/mes. *Standard*: mínimo $50/mes. **El costo del RAG lo dominan los read units (queries), no el storage.**

### Cálculo por operación

**(a) Por documento — extracción + indexación.** Supuesto: ~2.000 tokens de entrada (contenido + prompt) y ~400 de salida (el JSON estructurado); documento ~8 KB de texto → ~16 chunks.

- *Generación (extracción)*: con **Gemini 2.5 Flash** → `2000/1e6×0.30 + 400/1e6×2.50 ≈ $0.0016`. Con **Claude Haiku 4.5** → `2000/1e6×1 + 400/1e6×5 ≈ $0.0040`.
- *Embeddings (indexación)*: ~8 KB → `8 × $0.00004 ≈ $0.0003`.
- *Pinecone writes*: ~16 chunks ≈ 16 WU → `16/1e6 × $4 ≈ $0.00006`.
- **Total ≈ el costo de generación** ($0.0016–$0.0040); la indexación suma < $0.0004 (sub-décima de centavo).

> **Medición real** (no estimada): un `/extract` típico de la factura de prueba con `gemini-2.5-flash` consumió **708 tokens in / 184 out** → `708/1e6×0.30 + 184/1e6×2.50 ≈ $0.00067`, menos de **un décimo de centavo** por documento. Confirma el orden de magnitud de la estimación de arriba.

**(b) Por pregunta del chat — embedding + retrieval + generación.** Supuesto: pregunta ~100 caracteres; retrieval top-k=4 (~2.000 caracteres ≈ ~500 tokens de contexto); prompt de chat ~1.500 tokens de entrada y ~300 de salida.

- *Embedding de la pregunta*: ~100 chars → `~$0.000004`. Despreciable.
- *Retrieval (Pinecone read)*: 1 query ≈ ~5 RU → `5/1e6 × $16 ≈ $0.00008`. Pequeño, pero es **el costo de infra dominante del RAG** (read units, no storage).
- *Generación (respuesta anclada)*: con **Gemini 2.5 Flash** → `1500/1e6×0.30 + 300/1e6×2.50 ≈ $0.0012`. Con **Claude Haiku 4.5** → `1500/1e6×1 + 300/1e6×5 ≈ $0.0030`.
- **Total ≈ el costo de generación** ($0.0012–$0.0030) + ~$0.00008 de retrieval.

### Por volumen (extracción, 2.000 in / 400 out)

| Volumen | Flash-Lite | Gemini 2.5 Flash | Claude Haiku 4.5 | Claude Sonnet 4.6 | Claude Opus 4.8 |
|---|---|---|---|---|---|
| por doc | ~$0.00036 | ~$0.0016 | ~$0.0040 | ~$0.012 | ~$0.020 |
| 1k docs | ~$0.36 | ~$1.6 | ~$4 | ~$12 | ~$20 |
| 10k docs | ~$3.6 | ~$16 | ~$40 | ~$120 | ~$200 |
| 100k docs | ~$36 | ~$160 | ~$400 | ~$1.200 | ~$2.000 |

> El insight de diseño no son los números exactos, sino que **elegir el modelo correcto por tarea mueve el costo ~50–60×** (Flash-Lite vs Opus por documento), que el **prompt caching** abarata el system prompt fijo repetido (−90 % sobre esa porción del input), que el **Batch API** corta a la mitad las cargas async, y que **embeddings + vector store son ruido** frente a la generación. Por eso la palanca #1 es *modelo por tarea*, no optimizar infra.

---

## Evaluación y reliability

No se construye un sistema de evaluación completo (el challenge pide explicarlo, no implementarlo). Estrategia:

### Medir calidad del output

La extracción estructurada es medible, a diferencia del texto libre:

- **Validación de schema** — tasa de outputs estructuralmente válidos.
- **Golden dataset** — un set de inputs con su output esperado (ground truth); métricas a nivel de campo: precisión/recall, exact match, field-level accuracy.
- **Warnings heurísticos** — proporción de extracciones marcadas como dudosas.
- Para el Q&A/RAG (más difícil): faithfulness/groundedness (¿la respuesta se apoya en el contexto recuperado?) y LLM-as-judge.

### Detectar regresiones tras cambios de prompt/modelo

- Cada output registra su versión de prompt y modelo.
- **Suite de regresión**: correr el golden dataset contra la versión nueva antes de promoverla y comparar métricas contra la anterior; si caen, no se promueve.
- **Shadow testing**: correr la versión nueva en paralelo sobre tráfico real, sin afectar al usuario, y comparar.
- Prompts y modelos se tratan como código: versionado, tests y CI.

### Manejar "la IA responde mal" en producción

Principio: se asume que el modelo se va a equivocar y el sistema se diseña para que el error sea detectable, recuperable y no catastrófico.

- **Validación + reintento** antes de devolver (si falla el schema o las heurísticas).
- **Transparencia en la UX** — mostrar incertidumbre, permitir refinar/re-preguntar; no presentar el output como verdad absoluta.
- **Human-in-the-loop** — el usuario marca un output como incorrecto; ese feedback alimenta el golden dataset.
- **Fallback honesto** — ante baja confianza, "no pude extraer X con certeza" en lugar de alucinar.
- **Guardrails post-hoc** — validaciones de sentido (una fecha extraída debe ser una fecha válida; rangos razonables).
