# Modelo de datos

Esquema, relaciones y governance de datos (qué se guarda, por cuánto tiempo, PII, logging, auditoría). La elección de PostgreSQL como motor y su justificación están en [`decisions.md`](decisions.md); la observabilidad técnica, en [`architecture.md`](architecture.md).

---

## Esquema

Los datos relacionales viven en PostgreSQL. Los **embeddings viven en Pinecone**, no en la base relacional — Postgres guarda el estado y la auditoría, Pinecone guarda los vectores para el retrieval.

```mermaid
erDiagram
    USERS ||--o{ DOCUMENTS : owns
    DOCUMENTS ||--o{ EXTRACTIONS : produces
    USERS ||--o{ CONVERSATIONS : starts
    DOCUMENTS ||--o{ CONVERSATIONS : about
    CONVERSATIONS ||--o{ MESSAGES : contains
    USERS {
        uuid id PK
        string email
        string password_hash
        timestamp created_at
    }
    DOCUMENTS {
        uuid id PK
        uuid user_id FK
        string source
        string status
        timestamp created_at
    }
    EXTRACTIONS {
        uuid id PK
        uuid document_id FK
        jsonb result
        jsonb warnings
        string prompt_version
        string model
        timestamp created_at
    }
    CONVERSATIONS {
        uuid id PK
        uuid user_id FK
        uuid document_id FK
        timestamp created_at
    }
    MESSAGES {
        uuid id PK
        uuid conversation_id FK
        string role
        text content
        jsonb sources
        timestamp created_at
    }
```

### Entidades

- **users** — identidad y credenciales (password hasheado, nunca en claro).
- **documents** — metadata del contenido subido (origen, estado de procesamiento). No necesariamente el texto crudo (ver abajo).
- **extractions** — el structured output validado (`result`), los `warnings` heurísticos, y la versión de prompt y el modelo que lo generaron (clave para auditoría y regresiones).
- **conversations / messages** — el historial de Q&A (RAG) sobre un documento; cada mensaje guarda las `sources` recuperadas que lo respaldan.

---

## Relaciones

- Un usuario tiene N documentos.
- Un documento produce N extracciones.
- Un usuario inicia N conversaciones; cada conversación es sobre un documento y contiene N mensajes.

El dominio es genuinamente relacional, lo que respalda la elección de un motor relacional.

---

## Qué se persiste vs qué no

**Se persiste:** metadata de usuario, metadata de documento, el structured output de cada extracción, el historial de conversaciones, y —por trazabilidad— la versión de prompt y el modelo de cada output, más métricas (tokens, costo, latencia).

**No se persiste:** las API keys (viven en el gestor de secrets, ver [`runbook.md`](runbook.md)); el contenido crudo dentro de logs; PII innecesaria.

**Decisión sobre el contenido crudo del documento** — punto de criterio. Guardar el texto crudo completo facilita reproceso y auditoría, pero si contiene PII es un riesgo. La postura es **minimización de datos**: se persiste el resultado estructurado (lo que el usuario necesita) y los chunks necesarios para el RAG van a Pinecone como embeddings; el documento crudo completo no se retiene más allá del procesamiento, o se cifra con retención corta si el reproceso lo justifica.

---

## Retención

Política explícita por tipo de dato:

- **Outputs estructurados y conversaciones** — se retienen mientras sean datos útiles del usuario.
- **Inputs crudos** (texto/documento original) — el mínimo: se borran tras el procesamiento, o con un TTL corto si se necesita reproceso.

Justificación: menos datos retenidos = menor superficie de riesgo y compliance más simple (lógica tipo derecho al olvido). Implementación: TTL a nivel de fila o un job de limpieza programado.

---

## PII

- **Cifrado en reposo** (Postgres + KMS) y acceso restringido por IAM.
- **No persistir el crudo** si no es necesario (ver minimización).
- **No loguear PII** (ver logging).

Honestidad de alcance: la detección y redacción automática completa de PII es un proyecto en sí. Para este alcance, la mitigación realista es minimización + cifrado en reposo + no loguear contenido crudo + acceso restringido. El límite se documenta como tal en lugar de pretender cobertura total.

---

## Logging

Desde la óptica de privacidad. Los campos concretos que se loguean (request id, modelo, versión de prompt, tokens, latencia, costo, estado) están listados en [`architecture.md`](architecture.md); acá importa el criterio de qué queda **fuera** del log:

- **Nunca se loguea**: el contenido crudo del usuario ni ningún campo con PII.
- Los logs guardan solo metadata operativa, nunca payloads ni datos sensibles.

Sirven para debugging, auditoría de uso y análisis de costo — no como almacén de datos.

---

## Auditability

Cada extracción y cada respuesta quedan asociadas a **quién** las pidió, **cuándo**, y con **qué versión de prompt y modelo** se generaron. Esto habilita:

- Reproducir una decisión del modelo (misma versión de prompt + modelo).
- Auditar el uso por usuario y por recurso.
- Detectar regresiones cuando cambia un prompt o un modelo (ver [`ai_design.md`](ai_design.md)).

La versión de prompt y el modelo, persistidos en cada `extraction` y `message`, son la pieza que conecta el dato con la decisión que lo produjo.
