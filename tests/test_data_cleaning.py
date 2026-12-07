"""Unit tests for ml/scripts/data_cleaning.py."""

import pandas as pd

from ml.scripts.data_cleaning import (
    TOKEN_NUM,
    TOKEN_TEL,
    TOKEN_URL,
    clean_dataframe,
    clean_text,
)


def test_clean_text_decodes_html_entities():
    raw = "Hola &amp; bienvenido: su saldo es &lt;100&gt; &quot;gratis&quot;."
    assert clean_text(raw) == 'Hola & bienvenido: su saldo es <100> "gratis".'


def test_clean_text_maps_imc25_markers():
    raw = (
        "Visita <URL> o llama al <PHONE_NUMBER> antes del <DATE_TIME> por <NUMBER> EUR."
    )
    cleaned = clean_text(raw)
    assert TOKEN_URL in cleaned
    assert TOKEN_TEL in cleaned
    assert cleaned.count(TOKEN_NUM) == 2
    assert "<URL>" not in cleaned
    assert "<PHONE_NUMBER>" not in cleaned
    assert "<DATE_TIME>" not in cleaned
    assert "<NUMBER>" not in cleaned


def test_clean_text_discards_entity_location_nrp_markers():
    raw = "Hola <NAMED_ENTITY>, tu paquete en <LOCATION> de <NRP> está listo."
    cleaned = clean_text(raw)
    assert "<NAMED_ENTITY>" not in cleaned
    assert "<LOCATION>" not in cleaned
    assert "<NRP>" not in cleaned
    assert cleaned == "Hola , tu paquete en de está listo."


def test_clean_dataframe_drops_empty_and_normalizes_labels():
    df = pd.DataFrame(
        [
            {"text": "  Hola mundo  ", "label": " HAM "},
            {"text": "<NAMED_ENTITY> <LOCATION>", "label": "spam"},
            {"text": "Gana premio en <URL>", "label": "SPAM"},
        ]
    )
    cleaned = clean_dataframe(df)
    assert len(cleaned) == 2
    assert list(cleaned["label"]) == ["ham", "spam"]
    assert cleaned.loc[1, "text"] == f"Gana premio en {TOKEN_URL}"
