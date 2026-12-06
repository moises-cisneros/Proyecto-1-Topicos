"""Router de bienvenida y estado de salud del servicio."""

from datetime import datetime, timezone

from fastapi import APIRouter, Request

from api.database import check_db_connection
from api.schemas import HealthResponse

router = APIRouter()


@router.get("/", summary="Ruta raíz de bienvenida")
async def root():
    """Ruta raíz que confirma la ejecución del servicio y enlaza a la documentación."""
    return {
        "service": "SMS Sentinel API",
        "status": "UP",
        "version": "1.0.0",
        "docs_url": "/docs",
        "health_url": "/health",
        "metrics_url": "/metrics",
        "history_url": "/history",
        "nlp_debug_url": "/nlp/debug",
    }


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Verificar estado de salud y disponibilidad del modelo y base de datos",
)
async def health_check(request: Request):
    """Retorna el estado de operatividad de la API, modelo cargado, estado de BD y marca de tiempo."""
    pipeline_loaded = getattr(request.app.state, "pipeline", None) is not None
    model_name = getattr(request.app.state, "model_name", "None")
    db_connected = check_db_connection()
    current_status = "UP" if pipeline_loaded else "DOWN"

    return HealthResponse(
        status=current_status,
        model_loaded=pipeline_loaded,
        model_name=model_name,
        version="1.0.0",
        timestamp=datetime.now(timezone.utc).isoformat(),
        database_connected=db_connected,
    )
