# Decisiones técnicas

Cada decisión está anclada a los requisitos del challenge, no a preferencias. El formato es deliberado: qué se eligió, por qué, qué se descartó y qué trade-off se asume. Reconocer el trade-off es parte de la decisión.

Contexto base: caso de uso elegido = **extracción de datos estructurados + Q&A con RAG** sobre el contenido. Cubre los tres puntos del 1.1 (submit / interact / structured output) y toca extracción *y* RAG, que es lo que el rol valora. Se descartaron "Q&A puro" (menos structured output) y "summarize/classify" (no ejercita RAG).

---

## 1. Híbrido Node + Python vs servicio único

**Decisión:** `gateway` en Node.js (API, auth, orquestación) + `ai-service` en Python/FastAPI (capa de IA).

**Razón:** el challenge pide Node para el backend (*"Use Node.js, preferred"*) y Python es el lenguaje natural de la IA (Pydantic, ecosistema RAG). El split pone cada lenguaje donde rinde y cumple el requisito explícito.

**Descartado:**
- *Servicio único en Python* — más simple y autorizado por el reclutador, pero no muestra Node, que el challenge prefiere.
- *Servicio único en Node* — obligaría a la capa de IA a un ecosistema menos maduro.

**Trade-off:** mayor complejidad operativa (dos runtimes, un salto de red). Se asume a cambio de cumplir el requisito y separar responsabilidades, y se mitiga con un contrato REST limpio y `docker-compose`. Si el plazo lo exigiera, colapsar a un único servicio Python es un fallback legítimo.

---

## 2. PostgreSQL vs MongoDB vs DynamoDB

**Decisión:** PostgreSQL como persistence layer.

**Razón:** el dominio es relacional (usuario → documentos → extracciones → conversaciones), con necesidad de auditoría y queries variables que SQL sirve de forma nativa, además de garantías ACID. Es, además, lo más rápido de implementar bien en el plazo.

**Descartado:**
- *MongoDB* — brillaría con documentos heterogéneos sin relaciones; acá se perderían joins e integridad referencial a cambio de una flexibilidad que el dato no necesita.
- *DynamoDB* — exige modelar por access-pattern de antemano y es flojo para queries ad-hoc y auditoría; over-dimensionado para el scope.

**Trade-off:** menos "serverless-native" que DynamoDB. Se asume porque el fit del dato manda sobre la afinidad con el cloud. La persistencia está tras un repositorio, así que cambiar el motor es una decisión aislada.

---

## 3. Pinecone vs pgvector

**Decisión:** Pinecone como vector store del flujo RAG.

**Razón:** vector store dedicado, alineado con lo que la JD nombra y con el bonus del challenge. Índice **Dense / 768 / cosine**; los embeddings reales (`gemini-embedding-001`) se truncan a 768 dims (MRL) para igualar esa dimensión sin recrear el índice (ver [`ai_design.md`](ai_design.md)).

**Descartado:** *pgvector* — mantendría los vectores en la misma Postgres (una pieza menos de infra) y alcanza de sobra para este volumen; se documenta como la alternativa preferible a escala chica.

**Trade-off:** un almacén externo extra para mantener. Se mitiga con una interfaz `VectorStore` (`PineconeStore` / `PgVectorStore`) que permite migrar sin tocar la lógica de RAG.

---

## 4. LangChain para orquestar el RAG (vs implementación directa)

**Decisión:** LangChain orquesta el RAG de punta a punta: chunking (`RecursiveCharacterTextSplitter`), embeddings (`Embeddings`), vector store (`InMemoryVectorStore` / `PineconeVectorStore`), retrieval (`similarity_search_with_score`) y generación vía una **chain LCEL** (`prompt | chat model`). Tanto la indexación como el retrieval usan el **mismo** vector store y embeddings, garantizando consistencia.

**Razón:** orquesto el RAG con LangChain porque es la base sobre la que el sistema evoluciona a un patrón **agéntico (LangGraph)**, que es la dirección del producto: a medida que el Q&A crezca a multi-step retrieval, re-ranking, tool use o multi-turn con memoria, LangChain/LangGraph es el camino natural sin reescribir el pipeline. Para un pipeline puramente lineal una implementación directa sería igual de válida y con más control fino; elegí LangChain por la **trayectoria del sistema, no por defecto** ni por moda. Beneficio inmediato concreto: cambiar de proveedor de generación (Claude/Gemini/mock) o de vector store (in-memory/Pinecone) es intercambiar una pieza, no tocar la lógica del flujo.

**Asimetría deliberada — extracción vs RAG:** la **extracción NO usa LangChain**; invoca el provider con **tool calling directo** (`tool_choice` forzado) porque ahí lo que importa es el control fino del structured output forzado contra un schema Pydantic, y una capa de orquestación no aporta. El **RAG sí usa LangChain** porque es un pipeline de varias etapas (retrieve → augment → generate) destinado a crecer. Cada lado usa la herramienta que su problema pide; la asimetría es una decisión, no una inconsistencia.

**Descartado:** *implementación directa del RAG* — da más control y transparencia sobre prompt y costos, sin dependencia externa; es preferible para un RAG estrictamente mínimo y estático. Se descarta por la trayectoria agéntica esperada.

**Trade-off:** dependencia pesada con breaking changes frecuentes. Se mitiga acotando LangChain a la orquestación del RAG (la extracción queda libre de él) y manteniendo el control de costos explícito. La groundedness se preserva con un umbral de score propio (`effective_rag_min_score`) sobre el retrieval de LangChain, **calibrado por backend** porque el score depende del espacio de embeddings: **0.1** en el hashing léxico del mock (texto ajeno → cosine ≈ 0) y **0.63** en las embeddings semánticas reales (donde hasta una pregunta ajena puntúa ~0.5); calibración y sus límites en [`ai_design.md`](ai_design.md). El modo mock (embeddings de hashing léxico + chat model fake) permite correr y demostrar todo sin API keys.

---

## 5. ECS Fargate vs EKS vs Lambda

**Decisión:** ECS Fargate para los contenedores; Lambda para el worker async.

**Razón:** Fargate da contenedores serverless sin gestionar nodos, con escala bajo demanda y latencia predecible para inferencia interactiva.

**Descartado:**
- *EKS* — Kubernetes aporta control fino a costa de sobrecarga operativa; over-engineering para este scope.
- *Lambda para el servicio interactivo* — cold starts y límite de tiempo lo hacen mal candidato para inferencia con latencia variable. Sí encaja para el worker async que consume de la cola.

**Trade-off:** menos control granular que EKS; innecesario acá.

---

## 6. Provider abstraction (Strategy)

**Decisión:** interfaz `LLMProvider` con implementaciones Claude / Gemini / Mock, seleccionables por configuración.

**Razón:** el challenge pide poder cambiar de proveedor. La abstracción además habilita el `MockProvider` (correr la app y los tests sin API key), el fallback entre proveedores y la elección de modelo por costo.

**Descartado:** *cliente del proveedor hardcodeado* — acopla la lógica a un proveedor, impide testear sin key y no deja fallback.

**Trade-off:** una capa de indirección extra; justificada directamente por el requisito.

**Embedder independiente del provider de generación:** `get_embeddings()` selecciona el embedder **solo por `VECTOR_STORE`** (mock → hashing léxico; pinecone → Gemini), nunca por `LLM_PROVIDER`. Por eso Claude-como-generador nunca le pide embeddings a Anthropic (que no tiene endpoint de embeddings): con `VECTOR_STORE=pinecone` los embeddings salen de Gemini aunque el generador sea Claude. Generación y embeddings son ejes ortogonales. Verificado E2E con la rama Claude (`claude-sonnet-4-6`) sobre retrieval mock, aislando la generación del embedder.

---

## 7. N-Layer simplificada vs Hexagonal / Clean completo

**Decisión:** arquitectura N-Layer (router → service → repository/client), con Strategy y Repository donde aportan.

**Razón:** cumple SOLID donde resuelve un problema real (switch de providers, persistencia aislada) sin la ceremonia de una arquitectura Hexagonal o Clean completa. Los patrones emergen del problema, no se imponen.

**Descartado:** *Hexagonal / Clean Architecture completa* — over-engineering para un alcance de 6–10 h; sumaría capas y puertos/adaptadores sin beneficio proporcional.

**Trade-off:** menos "puro" en lo arquitectónico; gana simplicidad y velocidad de entrega, que es lo que el scope pide.

---

## 8. Autenticación: el gateway es dueño de `users`

**Decisión:** el `gateway` (Node) maneja la autenticación end-to-end (register/login, hash de password, emisión y verificación de JWT) y es el único que escribe la tabla `users`, vía cliente `pg` sobre la misma instancia Postgres. El `ai-service` sigue siendo dueño de `documents`/`extractions`/`conversations`/`messages`.

**Razón:** la autenticación es responsabilidad del borde; ubicarla en el gateway mantiene al `ai-service` enfocado en la IA y cumple el requisito de auth en el backend Node. El `user_id` viaja en el JWT y se pasa al `ai-service` en cada request.

**Descartado:** *que el `ai-service` exponga endpoints de user que el gateway consuma* — más puro (un único dueño de la DB) pero agrega piezas y latencia sin beneficio para este scope.

**Trade-off:** dos servicios comparten la instancia Postgres, no la lógica — cada uno tiene su dominio de tablas y el gateway nunca toca las de IA. Es acoplamiento a nivel de infraestructura, aceptable para este alcance; a mayor escala se separarían en instancias o con un servicio de identidad dedicado.

---

## 9. Adaptación del schema de tool calling a Gemini

**Decisión:** el `GeminiProvider` adapta el schema de extracción con `_to_gemini_schema()` antes de pasarlo como function declaration.

**Razón:** Gemini acepta solo un *subset* de JSON Schema y rechaza lo que Pydantic v2 emite para modelos anidados: `$defs`/`$ref` (referencias) y `anyOf` (campos `Optional`). El helper hace inline de los `$ref` contra `$defs` y colapsa `anyOf: [T, null]` → `T` con `nullable=true`, descartando claves no soportadas. El schema **genérico** (`ExtractionData.model_json_schema()`) queda intacto porque Claude sí acepta `$defs`/`$ref`; la adaptación es local al provider que la necesita.

**Trade-off:** un poco de lógica de traducción por proveedor en lugar de un schema único universal. Es el costo de soportar dialectos distintos de tool calling; queda aislada en el provider y no contamina el pipeline.

**Confirmado ejecutando ambas ramas reales** (no solo por diseño): Claude (`claude-sonnet-4-6`) acepta el schema genérico de Pydantic con `$defs`/`$ref`/`anyOf` **directo** como `input_schema`, sin sanitizer; Gemini falla con ese mismo schema (`Unknown field for Schema: $defs`) y necesita `_to_gemini_schema()`. El contraste de dialectos es real, no teórico.

---

## 10. Umbral de groundedness por backend (no constante)

**Decisión:** el filtro de relevancia del RAG (`effective_rag_min_score`) usa un umbral **distinto según el backend de embeddings**: `0.1` para el mock (hashing léxico) y `0.63` para las embeddings semánticas reales (Gemini, índice cosine).

**Razón:** el score de similitud no vive en la misma escala en ambos espacios. En el hashing léxico, el texto no relacionado da cosine ≈ 0, así que un piso bajo (0.1) discrimina. En embeddings semánticos densos hay **anisotropía**: hasta una pregunta de otro dominio puntúa ~0.5 contra cualquier documento, de modo que 0.1 dejaría pasar ruido como si fuera contexto válido. Un único umbral no sirve para ambos. El 0.63 se calibró midiendo dos poblaciones (preguntas con y sin soporte) sobre documentos reales y eligiendo el punto medio de la separación; el detalle (tabla de scores, gap, límites de la calibración) está en [`ai_design.md`](ai_design.md) §Groundedness y calibración del umbral.

**Descartado:** *un umbral absoluto único* — frágil porque acopla la calibración a un espacio de embeddings concreto. *No filtrar y dejar que el LLM decida* — funciona pero gasta tokens pasando contexto irrelevante y diluye la señal de "sin soporte → sources vacías".

**Trade-off:** el umbral absoluto, aun calibrado, es un proxy imperfecto (el caso adversarial —pregunta del mismo dominio sin respuesta— comparte vocabulario y achica el gap). Se documenta como calibración de MVP; en producción se reforzaría con un umbral relativo sobre el gap top-k, reranking, o juicio de suficiencia delegado al LLM.
