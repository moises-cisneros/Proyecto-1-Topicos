"""Configuración global de fixtures y rutas para la suite de pruebas de SMS Sentinel."""

import os
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
_PACKAGES = _ROOT / "packages"
_APPS = _ROOT / "apps"

for p in [str(_ROOT), str(_PACKAGES), str(_APPS)]:
    if p not in sys.path:
        sys.path.insert(0, p)

# Service URLs come from the environment, never from code defaults; agent.main builds its app at import time.
os.environ.setdefault("LLM_BASE_URL", "http://llm.test/v1")
os.environ.setdefault("LLM_MODEL", "test-model")
os.environ.setdefault("PREDICT_BASE_URL", "http://predict.test")

try:
    import pipeline
    import pipeline.models
    import pipeline.nlp

    sys.modules["src"] = pipeline
    sys.modules["src.nlp"] = pipeline.nlp
    sys.modules["src.models"] = pipeline.models
except ImportError:
    pass
