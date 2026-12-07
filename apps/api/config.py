"""Configuración centralizada de rutas y variables de entorno para SMS Sentinel API."""

import os
from pathlib import Path

_API_DIR = Path(__file__).resolve().parent
_APPS_DIR = _API_DIR.parent
_ROOT_DIR = _APPS_DIR.parent

DEFAULT_MODEL_PATH = Path(
    os.getenv("MODEL_PATH", "ml/models/spam_detector_pipeline.joblib")
)
DEFAULT_METRICS_PATH = Path(os.getenv("METRICS_PATH", "ml/models/metrics.json"))

CORS_ALLOW_ORIGINS = ["*"]


def resolve_path(target_path: Path) -> Path:
    """Resuelve la ruta absoluta de un archivo buscando desde cwd o raíz del proyecto."""
    if target_path.is_absolute() and target_path.exists():
        return target_path

    if target_path.exists():
        return target_path.resolve()

    for candidate_root in [_ROOT_DIR, _APPS_DIR, _API_DIR, Path.cwd()]:
        candidate = candidate_root / target_path
        if candidate.exists():
            return candidate.resolve()

    return target_path.resolve()
