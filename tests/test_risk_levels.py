"""Pruebas unitarias para los límites de compute_risk_level (HU-30)."""

import pytest

from api.services.inference import compute_risk_level


@pytest.mark.parametrize(
    "probability,expected",
    [
        (0.0, "BAJO"),
        (0.20, "BAJO"),
        (0.3999, "BAJO"),
        (0.40, "MEDIO"),
        (0.50, "MEDIO"),
        (0.7499, "MEDIO"),
        (0.75, "CRÍTICO"),
        (0.90, "CRÍTICO"),
        (1.0, "CRÍTICO"),
    ],
)
def test_risk_level_thresholds(probability: float, expected: str):
    """Valida las transiciones exactas de BAJO (<0.40), MEDIO (>=0.40) y CRÍTICO (>=0.75)."""
    assert compute_risk_level(probability) == expected
