"""Router de consulta de historial de auditoría paginado en PostgreSQL."""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from api.database import get_db
from api.models_db import MessageAudit
from api.schemas import HistoryResponse

logger = logging.getLogger("sms_sentinel.api")
router = APIRouter()


@router.get(
    "/history",
    response_model=HistoryResponse,
    summary="Consultar historial paginado de mensajes evaluados",
    status_code=status.HTTP_200_OK,
)
async def get_history(
    limit: int = Query(50, ge=1, le=500, description="Cantidad máxima de registros a retornar"),
    offset: int = Query(0, ge=0, description="Número de registros a omitir (desplazamiento)"),
    db: Optional[Session] = Depends(get_db),
):
    """Retorna el historial paginado de mensajes evaluados ordenados por fecha descendente."""
    if db is None:
        return HistoryResponse(total=0, limit=limit, offset=offset, records=[])

    try:
        total = db.query(func.count(MessageAudit.id)).scalar() or 0
        records = (
            db.query(MessageAudit)
            .order_by(MessageAudit.created_at.desc(), MessageAudit.id.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )
        return HistoryResponse(
            total=total,
            limit=limit,
            offset=offset,
            records=records,
        )
    except Exception as exc:
        logger.warning("Fallo al consultar historial en base de datos: %s", exc)
        return HistoryResponse(total=0, limit=limit, offset=offset, records=[])
