"""post_processor: jaula de schema (Pydantic) + warnings heurísticos. Es lo que distingue
'dato genuinamente ausente' de 'fallo de extracción' (ai_design.md)."""
import pytest
from pydantic import ValidationError

from app.ai.post_processor import process_extraction

_VALID = {
    "document_type": "invoice",
    "summary": "Factura de Acme Corp.",
    "entities": [{"name": "Acme Corp", "type": "organization"}],
    "key_dates": [{"label": "issue_date", "value": "2026-01-15"}],
    "amounts": [{"label": "total", "value": 1250.0, "currency": "USD"}],
}


def test_valid_output_passes_schema():
    extraction, warnings = process_extraction(_VALID, "Invoice from Acme Corp, total 1250 USD")
    assert extraction.document_type == "invoice"
    assert extraction.amounts[0].value == 1250.0
    assert warnings == []


def test_warns_when_amounts_empty_but_text_has_money_signals():
    raw = {**_VALID, "amounts": []}
    _, warnings = process_extraction(raw, "El total es $1,250.00 USD")
    assert any("amounts" in w for w in warnings)


def test_warns_when_dates_empty_but_text_has_date_signals():
    raw = {**_VALID, "key_dates": []}
    _, warnings = process_extraction(raw, "Emitida el 2026-01-15")
    assert any("key_dates" in w for w in warnings)


def test_no_false_warning_when_text_has_no_signals():
    # amounts vacío PERO el texto tampoco tiene señales numéricas → no debe avisar de amounts
    raw = {**_VALID, "amounts": []}
    _, warnings = process_extraction(raw, "Carta de presentación sin cifras")
    assert not any("amounts" in w for w in warnings)


def test_invalid_output_raises_validation_error():
    # falta el campo requerido document_type → la jaula de schema rechaza
    with pytest.raises(ValidationError):
        process_extraction({"summary": "x"}, "source")
