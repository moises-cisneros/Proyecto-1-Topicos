"""Unit tests for ml/scripts/data_dedup.py."""

import pandas as pd

from ml.scripts.data_dedup import (
    assign_group_keys,
    compute_group_key,
    deduplicate_dataframe,
    deduplicate_exact,
    deduplicate_quasi,
)


def test_deduplicate_exact_removes_identical_texts():
    df = pd.DataFrame(
        [
            {"text": "Hola, nos vemos a las 5", "label": "ham"},
            {"text": "Hola, nos vemos a las 5", "label": "ham"},
            {"text": "Gana un premio ya", "label": "spam"},
        ]
    )
    res = deduplicate_exact(df)
    assert len(res) == 2
    assert list(res["text"]) == ["Hola, nos vemos a las 5", "Gana un premio ya"]


def test_deduplicate_quasi_removes_normalized_variants():
    df = pd.DataFrame(
        [
            {"text": "Hola!! ¿Cómo estás?", "label": "ham"},
            {"text": "hola como estas", "label": "ham"},
            {"text": "Mensaje distinto", "label": "ham"},
        ]
    )
    res = deduplicate_quasi(df)
    assert len(res) == 2
    assert res.loc[0, "text"] == "Hola!! ¿Cómo estás?"
    assert res.loc[1, "text"] == "Mensaje distinto"


def test_assign_group_keys_preserves_existing_and_populates_missing():
    df = pd.DataFrame(
        [
            {"text": "Mensaje uno", "group_key": "custom_grp_1"},
            {"text": "Mensaje dos", "group_key": ""},
            {"text": "Mensaje tres", "group_key": None},
        ]
    )
    res = assign_group_keys(df)
    assert res.loc[0, "group_key"] == "custom_grp_1"
    assert res.loc[1, "group_key"] == compute_group_key("Mensaje dos")
    assert res.loc[2, "group_key"] == compute_group_key("Mensaje tres")
    assert res["group_key"].nunique() == 3


def test_deduplicate_dataframe_end_to_end():
    df = pd.DataFrame(
        [
            {"text": "Tu paquete está listo", "label": "spam", "group_key": ""},
            {"text": "Tu paquete está listo", "label": "spam", "group_key": ""},
            {"text": "tu paquete esta listo!", "label": "spam", "group_key": ""},
            {"text": "Nos vemos mañana", "label": "ham", "group_key": "grp_manual"},
        ]
    )
    res = deduplicate_dataframe(df)
    assert len(res) == 2
    assert res.loc[0, "group_key"].startswith("grp_")
    assert res.loc[1, "group_key"] == "grp_manual"
