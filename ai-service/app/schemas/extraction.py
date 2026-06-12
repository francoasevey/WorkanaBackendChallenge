from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

# ---------------------------------------------------------------------------
# Structured output — el schema al que se FUERZA la salida del LLM (tool calling).
# Caso: extraer datos estructurados de texto libre (facturas, contratos, etc.).
# ---------------------------------------------------------------------------


class ExtractedEntity(BaseModel):
    name: str = Field(description="Nombre de la entidad mencionada en el texto")
    type: str = Field(description="person | organization | location | other")


class ExtractedDate(BaseModel):
    label: str = Field(description="Qué representa la fecha, ej: issue_date, due_date")
    value: str = Field(description="Fecha en formato ISO 8601 (YYYY-MM-DD) si es posible")


class ExtractedAmount(BaseModel):
    label: str = Field(description="Qué representa el monto, ej: total, subtotal, tax")
    value: float = Field(description="Valor numérico del monto")
    currency: str | None = Field(default=None, description="Moneda (ISO 4217) si aplica")


class ExtractionData(BaseModel):
    """Datos estructurados extraídos del documento."""

    document_type: str = Field(description="Tipo de documento: invoice, contract, receipt, other")
    summary: str = Field(description="Resumen breve (1-2 frases) del contenido")
    entities: list[ExtractedEntity] = Field(default_factory=list)
    key_dates: list[ExtractedDate] = Field(default_factory=list)
    amounts: list[ExtractedAmount] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Contrato del endpoint POST /extract (architecture.md)
# ---------------------------------------------------------------------------


class ExtractRequest(BaseModel):
    content: str = Field(min_length=1, description="Texto o documento a procesar")
    schema_hint: str | None = Field(default=None, description="Pista opcional de qué extraer")
    # Provisto por el gateway autenticado (Bloque 2): el dueño de la extracción.
    # El ai-service crea/asegura un documento real para este usuario.
    user_id: UUID | None = None
    # Opcional: asociar a un documento ya existente. Tiene prioridad sobre user_id.
    document_id: UUID | None = None


class TokenUsage(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    input: int = Field(alias="in")
    output: int = Field(alias="out")


class ExtractionMetadata(BaseModel):
    model: str
    prompt_version: str
    tokens: TokenUsage
    latency_ms: int


class ExtractResponse(BaseModel):
    # document_id permite al cliente chatear (RAG) sobre el documento recién extraído.
    document_id: UUID
    extraction: ExtractionData
    warnings: list[str]
    metadata: ExtractionMetadata


# ---------------------------------------------------------------------------
# Lectura de la entidad persistida (DB → API)
# ---------------------------------------------------------------------------


class ExtractionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    result: dict[str, Any]
    warnings: list[Any]
    prompt_version: str
    model: str
    created_at: datetime
