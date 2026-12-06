"""SMS Sentinel - Microservicio REST API con FastAPI."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.config import CORS_ALLOW_ORIGINS
from api.database import init_db
from api.routers import health, history, metrics, nlp, predict
from api.routers.health import health_check, root  # noqa: F401
from api.routers.history import get_history  # noqa: F401
from api.routers.metrics import get_metrics  # noqa: F401
from api.routers.nlp import debug_nlp_pipeline  # noqa: F401
from api.routers.predict import (  # noqa: F401
    predict_batch_csv,
    predict_batch_json,
    predict_single,
)
from api.services.inference import load_metrics_file, load_ml_pipeline


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Ciclo de vida de la aplicación: carga artefactos en memoria e inicializa esquema de BD."""
    app.state.pipeline, app.state.model_name = load_ml_pipeline()
    app.state.metrics = load_metrics_file()
    init_db()
    yield
    app.state.pipeline = None
    app.state.metrics = None


app = FastAPI(
    title="SMS Sentinel API",
    description=(
        "Microservicio REST de alta velocidad para detección de Spam y Phishing en SMS "
        "en español utilizando NLP, Machine Learning y persistencia de auditoría en PostgreSQL."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# Configuración de CORS para integración con Frontend (puerto 3090)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ALLOW_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(predict.router)
app.include_router(nlp.router)
app.include_router(history.router)
app.include_router(metrics.router)
