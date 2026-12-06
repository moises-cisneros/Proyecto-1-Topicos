FROM python:3.12-slim

WORKDIR /app

# Copiar requirements e instalar dependencias
COPY apps/agent/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir --default-timeout=1000 --retries 5 -r requirements.txt

# Copiar módulos del servicio agente
COPY apps/agent/ /app/apps/agent/

# Variables de entorno
ENV PYTHONPATH=/app/apps:/app
ENV PORT=8000

EXPOSE 8000

CMD ["uvicorn", "agent.main:app", "--host", "0.0.0.0", "--port", "8000"]
