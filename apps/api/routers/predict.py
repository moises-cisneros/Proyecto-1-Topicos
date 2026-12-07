"""Router de inferencia individual y por lotes (JSON y CSV)."""

import io
import logging
import time

import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy.orm import Session

from api.database import get_db
from api.models_db import MessageAudit
from api.schemas import (
    BatchInput,
    BatchResponse,
    BatchSummary,
    MessageInput,
    PredictionResponse,
)
from api.services.inference import run_single_inference

logger = logging.getLogger("sms_sentinel.api")
router = APIRouter()


def _get_pipeline_or_503(request: Request):
    """Obtiene el pipeline cargado en app.state o lanza HTTP 503."""
    pipeline = getattr(request.app.state, "pipeline", None)
    if pipeline is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="El modelo de clasificación de SMS no está disponible en memoria.",
        )
    return pipeline


def _build_audit_record(message_text: str, pred: PredictionResponse) -> MessageAudit:
    """Construye un registro ORM MessageAudit a partir de una predicción."""
    return MessageAudit(
        message_text=message_text,
        prediction=pred.label,
        probability_spam=pred.spam_probability,
        probability_ham=pred.ham_probability,
        risk_level=pred.risk_level,
        detected_tokens=pred.detected_tokens,
        latency_ms=pred.latency_ms,
    )


def _persist_audits(
    db: Session | None,
    items: list[tuple[str, PredictionResponse]],
    error_context: str,
) -> None:
    """Persiste registros de auditoría con degradación elegante ante fallo de BD."""
    if db is None or not items:
        return
    try:
        audit_objects = [_build_audit_record(text, pred) for text, pred in items]
        if len(audit_objects) == 1:
            db.add(audit_objects[0])
        else:
            db.add_all(audit_objects)
        db.commit()
    except Exception as exc:
        db.rollback()
        logger.warning("%s: %s", error_context, exc)


def _summarize_batch(
    predictions: list[PredictionResponse],
    spam_count: int,
    ham_count: int,
    t_start: float,
) -> BatchResponse:
    """Calcula estadísticas agregadas y construye BatchResponse."""
    total = len(predictions)
    total_latency_ms = round((time.perf_counter() - t_start) * 1000, 2)
    avg_latency = round(total_latency_ms / total, 3) if total > 0 else 0.0
    spam_pct = round((spam_count / total) * 100, 2) if total > 0 else 0.0

    return BatchResponse(
        summary=BatchSummary(
            total=total,
            spam_count=spam_count,
            ham_count=ham_count,
            spam_percentage=spam_pct,
            avg_latency_ms=avg_latency,
        ),
        total_latency_ms=total_latency_ms,
        predictions=predictions,
    )


@router.post(
    "/predict",
    response_model=PredictionResponse,
    summary="Clasificar un mensaje SMS individual y auditar",
    status_code=status.HTTP_200_OK,
)
async def predict_single(
    message: MessageInput,
    request: Request,
    db: Session | None = Depends(get_db),
):
    """Clasifica un mensaje SMS individual devolviendo etiqueta, probabilidades y riesgo."""
    pipeline = _get_pipeline_or_503(request)
    pred = run_single_inference(pipeline, message.text)
    _persist_audits(
        db, [(message.text, pred)], "Fallo al persistir registro de auditoría"
    )
    return pred


@router.post(
    "/predict/batch",
    response_model=BatchResponse,
    summary="Clasificar un lote de mensajes SMS vía JSON",
    status_code=status.HTTP_200_OK,
)
async def predict_batch_json(
    batch: BatchInput,
    request: Request,
    db: Session | None = Depends(get_db),
):
    """Clasifica una colección de mensajes SMS enviados en formato JSON."""
    pipeline = _get_pipeline_or_503(request)

    t_start = time.perf_counter()
    predictions: list[PredictionResponse] = []
    spam_count = 0
    ham_count = 0

    for msg in batch.messages:
        pred = run_single_inference(pipeline, msg.text)
        predictions.append(pred)
        if pred.label == "spam":
            spam_count += 1
        else:
            ham_count += 1

    _persist_audits(
        db,
        [(msg.text, p) for msg, p in zip(batch.messages, predictions)],
        "Fallo al persistir lote en base de datos",
    )
    return _summarize_batch(predictions, spam_count, ham_count, t_start)


@router.post(
    "/predict/batch/csv",
    response_model=BatchResponse,
    summary="Clasificar un lote de mensajes SMS vía archivo CSV",
    status_code=status.HTTP_200_OK,
)
async def predict_batch_csv(
    request: Request,
    file: UploadFile = File(...),
    db: Session | None = Depends(get_db),
):
    """Procesa y clasifica un archivo CSV que contiene mensajes SMS."""
    pipeline = _get_pipeline_or_503(request)

    if not file.filename.endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El archivo proporcionado debe tener extensión .csv",
        )

    content = await file.read()
    try:
        df = pd.read_csv(io.BytesIO(content))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Error al analizar el archivo CSV: {str(exc)}",
        ) from exc

    target_col = None
    for candidate in ["text", "text_es", "sms", "mensaje", "content"]:
        if candidate in df.columns:
            target_col = candidate
            break

    if target_col is None:
        if len(df.columns) > 0:
            target_col = df.columns[0]
        else:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="El archivo CSV no contiene columnas válidas.",
            )

    texts = df[target_col].dropna().astype(str).tolist()
    if not texts:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El archivo CSV no contiene registros de texto no nulos.",
        )

    if len(texts) > 1000:
        texts = texts[:1000]

    t_start = time.perf_counter()
    predictions: list[PredictionResponse] = []
    valid_texts: list[str] = []
    spam_count = 0
    ham_count = 0

    for text in texts:
        clean_text = text.strip()
        if not clean_text:
            continue
        pred = run_single_inference(pipeline, clean_text)
        predictions.append(pred)
        valid_texts.append(clean_text)
        if pred.label == "spam":
            spam_count += 1
        else:
            ham_count += 1

    if not predictions:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Ningún registro del archivo CSV contiene texto procesable.",
        )

    _persist_audits(
        db,
        list(zip(valid_texts, predictions)),
        "Fallo al persistir lote CSV en base de datos",
    )
    return _summarize_batch(predictions, spam_count, ham_count, t_start)
