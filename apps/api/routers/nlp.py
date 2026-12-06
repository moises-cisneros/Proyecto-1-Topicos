"""Router de explicabilidad y depuración paso a paso del pipeline NLP."""

from fastapi import APIRouter, HTTPException, Request, status

from api.schemas import MessageInput, NLPDebugResponse
from pipeline.nlp.pipeline_builder import explain_text

router = APIRouter()


@router.post(
    "/nlp/debug",
    response_model=NLPDebugResponse,
    summary="Depurar y explicar el desglose paso a paso de transformaciones de NLP",
    status_code=status.HTTP_200_OK,
)
async def debug_nlp_pipeline(message: MessageInput, request: Request):
    """Retorna la traza secuencial de las 5 fases de transformación y top características TF-IDF.
    
    Permite auditar paso a paso cómo el mensaje crudo fue transformado por cada capa:
    1. original: Texto crudo sin alteraciones.
    2. normalized: Sustitución de URLs, teléfonos y números por tokens sintéticos.
    3. tokens: Extracción boundary-safe de palabras.
    4. no_stopwords: Depuración de stop words respetando la whitelist contextual.
    5. stemmed_or_lemmatized: Reducción morfológica con Snowball stemming.
    6. tfidf_top_features: Las 5 características con mayor peso TF-IDF en el vector.
    """
    pipeline = getattr(request.app.state, "pipeline", None)
    if pipeline is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="El modelo de clasificación de SMS no está disponible en memoria.",
        )

    return explain_text(message.text, pipeline=pipeline, top_n=5)
