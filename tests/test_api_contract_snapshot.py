"""Pruebas de integración que fijan el snapshot OpenAPI y contratos de respuesta de la API."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from api.main import app

ROOT = Path(__file__).resolve().parent.parent
OPENAPI_SNAPSHOT_PATH = ROOT / "docs" / "contracts" / "api.openapi.json"
API_MAIN_PATH = ROOT / "apps" / "api" / "main.py"


def test_openapi_matches_frozen_snapshot():
    """El esquema OpenAPI generado tras modularizar debe coincidir exactamente con el snapshot."""
    assert OPENAPI_SNAPSHOT_PATH.exists(), "Falta docs/contracts/api.openapi.json"
    expected_schema = json.loads(OPENAPI_SNAPSHOT_PATH.read_text(encoding="utf-8"))
    actual_schema = app.openapi()
    assert actual_schema == expected_schema


def test_expected_endpoints_and_methods_registered():
    """Todos los endpoints del contrato permanecen registrados con sus métodos HTTP."""
    paths = app.openapi()["paths"]
    expected_routes = {
        "/": "get",
        "/health": "get",
        "/predict": "post",
        "/predict/batch": "post",
        "/predict/batch/csv": "post",
        "/nlp/debug": "post",
        "/history": "get",
        "/metrics": "get",
    }
    for route, method in expected_routes.items():
        assert route in paths, f"Falta ruta {route} en OpenAPI"
        assert method in paths[route], f"Falta método {method.upper()} en {route}"


def test_main_module_is_thin_and_has_no_sys_path_hack():
    """apps/api/main.py debe tener menos de 100 líneas y no manipular sys.path."""
    source = API_MAIN_PATH.read_text(encoding="utf-8")
    lines = source.splitlines()
    assert len(lines) < 100, (
        f"main.py tiene {len(lines)} líneas (máximo permitido: < 100)"
    )
    assert "sys.path" not in source, (
        "main.py no debe modificar sys.path (lo resuelve PYTHONPATH)"
    )


def test_root_and_health_contract_responses():
    """Verifica códigos y estructura de respuesta de / y /health."""
    with TestClient(app) as client:
        root_resp = client.get("/")
        assert root_resp.status_code == 200
        root_data = root_resp.json()
        assert root_data == {
            "service": "SMS Sentinel API",
            "status": "UP",
            "version": "1.0.0",
            "docs_url": "/docs",
            "health_url": "/health",
            "metrics_url": "/metrics",
            "history_url": "/history",
            "nlp_debug_url": "/nlp/debug",
        }

        health_resp = client.get("/health")
        assert health_resp.status_code == 200
        health_data = health_resp.json()
        assert set(health_data.keys()) == {
            "status",
            "model_loaded",
            "model_name",
            "version",
            "timestamp",
            "database_connected",
        }
