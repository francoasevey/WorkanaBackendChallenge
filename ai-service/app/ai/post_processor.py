"""Etapa 3 del pipeline: response post-processing.

Valida la salida cruda del modelo contra el schema Pydantic (jaula estructural) y aplica
WARNINGS HEURÍSTICOS: señales de extracción dudosa (p. ej. un campo vacío cuando el texto
sugiere que debería tener datos). Distingue "dato genuinamente ausente" de "fallo de
extracción" (ai_design.md). No conoce providers ni cómo se construyó el prompt.
"""
import re

from app.schemas.extraction import ExtractionData

# Señales en el texto fuente que sugieren que un campo NO debería venir vacío.
_AMOUNT_SIGNAL = re.compile(r"[$€£¥]|\b\d+[.,]\d{2}\b|\b\d{4,}\b")
_DATE_SIGNAL = re.compile(
    r"\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b"
    r"|\b(ene|feb|mar|abr|may|jun|jul|ago|sep|oct|nov|dic"
    r"|jan|apr|aug|dec|february|march|april|june|july|august"
    r"|september|october|november|december)\w*\b",
    re.IGNORECASE,
)


def process_extraction(raw: dict, source_text: str) -> tuple[ExtractionData, list[str]]:
    """Valida `raw` contra el schema y devuelve (extraction, warnings).

    Lanza pydantic.ValidationError si `raw` no cumple el schema; el caller decide
    reintentar o rechazar.
    """
    extraction = ExtractionData.model_validate(raw)
    return extraction, _heuristic_warnings(extraction, source_text)


def _heuristic_warnings(extraction: ExtractionData, source_text: str) -> list[str]:
    warnings: list[str] = []

    if not extraction.summary.strip():
        warnings.append("summary vacío")

    if not extraction.amounts and _AMOUNT_SIGNAL.search(source_text):
        warnings.append("amounts vacío pero el texto contiene señales numéricas/monetarias")

    if not extraction.key_dates and _DATE_SIGNAL.search(source_text):
        warnings.append("key_dates vacío pero el texto contiene señales de fechas")

    if not extraction.entities:
        warnings.append("entities vacío: no se detectaron entidades en el documento")

    if extraction.document_type.strip().lower() in {"", "other", "unknown"}:
        warnings.append("document_type no identificado con confianza")

    return warnings
