"""Router de consulta de métricas de evaluación del modelo."""

from fastapi import APIRouter, HTTPException, Request, status

from api.services.inference import load_metrics_file

router = APIRouter()


@router.get(
    "/metrics",
    summary="Consultar métricas de evaluación del modelo en producción",
)
async def get_metrics(request: Request):
    """Retorna las métricas cuantitativas y cualitativas de evaluación del modelo."""
    metrics = getattr(request.app.state, "metrics", None)
    if metrics is None:
        metrics = load_metrics_file()
        if metrics is not None:
            request.app.state.metrics = metrics

    if metrics is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="El archivo de métricas de evaluación no está disponible.",
        )

    return metrics
