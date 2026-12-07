# Arquitectura de Software y Especificación Técnica (ARCHITECTURE.md)

## 1. Organización en Tres Paquetes Desacoplados (Monorepo)

El sistema se estructura bajo una arquitectura modular limpia compuesta por **3 paquetes especializados dentro de `packages/`**, garantizando desacoplamiento estricto de responsabilidades, alta cohesión y testeabilidad independiente:

```mermaid
flowchart TD
    subgraph P3["Paquete 3: packages/pipeline/ (NLP & Machine Learning Engine)"]
        NORM["pipeline.nlp: Normalizador Regex & Tokens Sintéticos"]
        STOP["pipeline.nlp: Stopwords con Whitelist Contextual"]
        MORPH["pipeline.nlp: Motor Dual (Snowball Stemming & Lemmatization)"]
        PIPE["pipeline.models: Pipeline Scikit-Learn (TF-IDF + Estimadores)"]
        SERIAL["ml/models/spam_detector_pipeline.joblib"]
    end

    subgraph P2["Paquete 2: apps/api/ (REST API Gateway & Persistencia)"]
        FASTAPI["FastAPI REST API (Puerto 8090)"]
        PYDANTIC["Validación Estricta Pydantic v2 (HTTP 422)"]
        SQLA["SQLAlchemy Pooling & Degradación Elegante"]
        DB["PostgreSQL 16 (Puerto 5439)"]
    end

    subgraph P1["Paquete 1: apps/web/ (Frontend Console & XAI)"]
        REACT["React 18 + Vite + Tailwind CSS (Puerto 3090)"]
        RESOURCES["resources/example/ (Ejemplos JSON desacoplados)"]
        XAI["NLPStepViewer (Explicabilidad forense)"]
        METRICS["MetricsDashboard (Matriz de confusión)"]
    end

    subgraph P4["Servicio 4: apps/agent/ (Agente Conversacional & Guardas)"]
        AGENT["FastAPI Agent Service (Puerto 8091)"]
        ROUTER["IntentRouter + Especialistas (Router / Prompt Chaining)"]
        TOOLS["ClassifyToolRunner (classify_message -> /predict)"]
        RUNS["DbRunRecorder (agent_runs) + Logs JSON"]
    end

    REACT -->|"Importación de Datos"| RESOURCES
    REACT <-->|"HTTP JSON / REST"| FASTAPI
    REACT <-->|"HTTP JSON (/agent/chat)"| AGENT
    AGENT --> ROUTER
    ROUTER --> TOOLS
    TOOLS -->|"POST /predict"| FASTAPI
    AGENT --> RUNS
    RUNS <--> DB
    FASTAPI --> PYDANTIC
    FASTAPI -->|"joblib.load() / predict()"| SERIAL
    FASTAPI <-->|"Audit Logging"| SQLA
    SQLA <--> DB
```

## 1.1 Contrato Compartido

La fuente única es `scripts/contract_map.py`; `tests/test_contracts.py` la verifica contra el código. `status` es `declared` (nombres y tipos definidos, endpoint pendiente) o `implemented`.

| Endpoint | Handler | Modelo de respuesta | Función web | Estado |
| --- | --- | --- | --- | --- |
| `GET /health` | `health_check` | `HealthResponse` | `checkHealth` | implemented |
| `POST /predict` | `predict_single` | `PredictionResponse` | `predictMessage` | implemented |
| `POST /predict/batch` | `predict_batch_json` | `BatchResponse` | `predictBatchJson` | implemented |
| `POST /predict/batch/csv` | `predict_batch_csv` | `BatchResponse` | `predictBatchCsv` | implemented |
| `POST /nlp/debug` | `debug_nlp_pipeline` | `NLPDebugResponse` | `debugNLP` | implemented |
| `GET /history` | `get_history` | `HistoryResponse` | `getHistory` | implemented |
| `GET /metrics` | `get_metrics` | `MetricsResponse` | `getMetrics` | implemented |
| `POST /agent/chat` (agente) | `agent_chat` | `AgentChatResponse` | `sendAgentMessage` | implemented |
| `GET /health` (agente) | `agent_health` | `AgentHealthResponse` | (no se consume en la web) | implemented |

* **Esquemas del agente:** `apps/agent/schemas.py` y `apps/web/src/services/agentTypes.ts` (`AgentRoute`: `analyze`, `question`, `missing_info`, `out_of_scope`, `tool_error`, `fallback`).
* **Límites:** `MAX_MESSAGE_CHARS = 1000`, `MAX_HISTORY_TURNS = 6`, `MAX_TOOL_CALLS = 2`, `TOOL_TIMEOUT_S = 5`, `LLM_TIMEOUT_S = 20` (`apps/agent/limits.py`; la web usa `AGENT_MAX_CHARS` y `AGENT_MAX_HISTORY`).
* **Puertos** (`apps/agent/ports.py`): `LLMClient.complete`, `ToolRunner.run`, `RunRecorder.record` y `AgentService.handle`, con dobles de prueba en `tests/agent/fakes.py`.
* **Herramientas del agente** (`apps/agent/tools/`): `classify_message` (`classify.py`) invoca `POST /predict` con timeout de `TOOL_TIMEOUT_S` (5 s) y construye `Verdict` directamente desde la respuesta del clasificador; `ClassifyToolRunner` (`registry.py`) implementa `ToolRunner` con lista blanca (`ALLOWED_TOOLS = {"classify_message"}`), validación de subcadena literal de `message_to_analyze` y límite de `MAX_TOOL_CALLS` (2) por solicitud.
* **Contrato de datos:** `ml/scripts/data_schema.py` (columnas, etiquetas, orígenes y particiones).

### Flujo y Patrones del Agente (`apps/agent/`)

`RouterAgentService` (`apps/agent/service.py`) implementa `AgentService` combinando **Router + Especialistas**, **Tool Use** y **Prompt Chaining** (`apps/agent/router.py`, `apps/agent/chain.py`, `apps/agent/prompts/`):

1. **Clasificación de intención (`IntentRouter`):** invoca al LLM en modo JSON (`json_mode=True`) con hasta un reintento ante JSON inválido; si persiste el error, enruta a `fallback`.
2. **Despacho por ruta:**
   - `analyze`: extrae el texto del SMS (si está vacío, degrada a `missing_info`), invoca `ToolRunner.run("classify_message", ...)` y, si tiene éxito, encadena al especialista de análisis delimitando el SMS en `<sms_data>...</sms_data>` como dato no confiable (el veredicto del clasificador nunca se sobreescribe). Si la herramienta falla o expira, devuelve `tool_error` con respuesta fija y sin segunda llamada al LLM.
   - `question`: responde mediante el especialista de preguntas sin invocar herramientas.
   - `missing_info` / `out_of_scope` / `fallback`: devuelven respuestas acotadas sin invocar herramientas.
3. **Historial y trazabilidad:** acota el historial a `MAX_HISTORY_TURNS = 6` turnos (mapeando `agent` -> `assistant`) y registra cada ejecución en `RunRecorder`.
4. **Composición (`apps/agent/composition.py`):** `build_default_app()` y `build_default_service()` ensamblan `RouterAgentService` con `OpenAILLMClient`, `ClassifyToolRunner` y `DbRunRecorder` a partir de `AgentConfig.from_env()` y `AGENT_DATABASE_URL`, y `apps/agent/main.py` expone la aplicación resultante al arrancar. La configuración es 100 % por entorno y falla al arrancar (`ConfigError`) si faltan `LLM_BASE_URL`, `LLM_MODEL` o `PREDICT_BASE_URL`; el código no define endpoints por defecto (`docker-compose.yml` solo completa `PREDICT_BASE_URL` con `http://api:8000` dentro de la red de Docker). `AGENT_DATABASE_URL` es opcional: sin ella (o si la conexión falla) el agente sigue respondiendo y solo emite el log JSON, sin guardar en `agent_runs`. La persistencia requiere `sqlalchemy` y `psycopg[binary]` (`apps/agent/requirements.txt`).

### Especificación de los 3 Paquetes

1. **`apps/web/` (Paquete Frontend):**
   - Consola visual de ciberseguridad construida en React 18, Vite, TypeScript y Tailwind CSS.
   - Escáner individual, ingesta masiva por lotes CSV, calibración de umbrales (Threshold Tuning 20-80%) y visor forense de explicabilidad paso a paso (`/nlp/debug`).
   - Cero cadenas de texto hardcodeadas: los ejemplos de prueba residen en `resources/example/samples.json`.

2. **`apps/api/` (Paquete Microservicio REST API):**
   - Servicio asíncrono FastAPI con ciclo de vida `lifespan` que mantiene el modelo serializado en memoria para inferencia en `< 5 ms`.
   - Estructura modular por responsabilidad:
     - `main.py`: creación de la app FastAPI, CORS, `lifespan` y registro de routers.
     - `config.py`: rutas de artefactos, variables de entorno y resolución de rutas (`resolve_path`).
     - `services/inference.py`: carga de modelo/métricas, `run_single_inference`, `compute_risk_level` y `extract_detected_tokens`.
     - `services/fast_scorer.py`: ruta rápida de puntuación (TF-IDF sublineal + regresión logística binaria) con salida idéntica a `Pipeline.predict`/`predict_proba`. Se cachea por pipeline cargado y se reconstruye si el pipeline se reajusta; otros pipelines usan la ruta estándar de scikit-learn.
     - `routers/`: endpoints separados en `health.py` (`/`, `/health`), `predict.py` (`/predict`, `/predict/batch`, `/predict/batch/csv`), `nlp.py` (`/nlp/debug`), `history.py` (`/history`) y `metrics.py` (`/metrics`).
     - `schemas.py`, `database.py` y `models_db.py`: contratos Pydantic v2 y persistencia transaccional en PostgreSQL (puerto 5439) con degradación elegante.

3. **`packages/pipeline/` (Paquete NLP & ML Engine):**
   - **`pipeline.nlp`**: Normalización con tokens sintéticos (`TOKEN_URL`, `TOKEN_TEL`, `TOKEN_NUM`), tokenización boundary-safe, stopwords con whitelist contextual y motor morfológico dual (Snowball Stemming y Lematización canónica en español).
   - **`pipeline.models`**: Entrenamiento determinista, optimización con 5-Fold Stratified Cross-Validation, evaluación con métricas por clase y exportación atómica a `.joblib` y `metrics.json`.
   - Principio de Pipeline Único: el preprocesamiento está encapsulado en `sklearn.pipeline.Pipeline`; el backend nunca reimplementa transformaciones manuales.

## 2. Aislamiento de Red y Puertos de Docker Compose

| Servicio | Contenedor | Host (Local) | Variable de Entorno | Descripción |
| :--- | :---: | :---: | :--- | :--- |
| **frontend** | `80` | **`3090`** | `VITE_API_URL=http://localhost:8090` | Servidor Nginx con compilado estático de React |
| **api** | `8000` | **`8090`** | `DATABASE_URL=postgresql://user:pass@db:5432/sms_sentinel_db` | API REST asíncrona FastAPI |
| **agent** | `8000` | **`8091`** | `LLM_BASE_URL`, `LLM_MODEL`, `PREDICT_BASE_URL` (obligatorias en el código; Compose completa solo `PREDICT_BASE_URL` con `http://api:8000`), `AGENT_DATABASE_URL` (opcional) | Servicio independiente de agente conversacional FastAPI |
| **db** | `5432` | **`5439`** | `POSTGRES_DB=sms_sentinel_db` | Motor PostgreSQL con volumen `sms_sentinel_postgres_data` |

La contraseña de PostgreSQL se fija al inicializar el volumen. Si cambia `DB_PASSWORD` después, hay que recrear el volumen (`docker compose down -v db`) o la autenticación falla. `AGENT_DATABASE_URL` debe usar la misma contraseña y el puerto publicado del host (`5439`).

## 3. Modelo de Datos Relacional (PostgreSQL)

### Tabla: `message_audits`

- `id`: `INTEGER PRIMARY KEY GENERATED ALWAYS AS IDENTITY`
- `created_at`: `TIMESTAMP WITH TIME ZONE DEFAULT NOW()`
- `message_text`: `TEXT NOT NULL`
- `prediction`: `VARCHAR(10) NOT NULL` (`ham` o `spam`)
- `probability_spam`: `FLOAT NOT NULL`
- `probability_ham`: `FLOAT NOT NULL`
- `risk_level`: `VARCHAR(15) NOT NULL` (`BAJO`, `MEDIO`, `CRÍTICO`)
- `detected_tokens`: `JSONB` (Lista de tokens clave encontrados como `TOKEN_URL`)
- `user_feedback`: `VARCHAR(10) NULL` (Corrección manual: `true_positive`, `false_positive`)

### Tabla: `agent_runs`

- `run_id`: `VARCHAR(128) PRIMARY KEY` (Identificador único de la ejecución del agente)
- `created_at`: `TIMESTAMP WITH TIME ZONE NOT NULL` (Marca de tiempo UTC de la ejecución)
- `route`: `VARCHAR(32) NOT NULL` (`analyze`, `question`, `missing_info`, `out_of_scope`, `tool_error`, `fallback`)
- `message_chars`: `INTEGER NOT NULL` (Longitud en caracteres del mensaje del usuario, sin almacenar texto completo si excede `MAX_MESSAGE_CHARS`)
- `tool_calls`: `JSON NOT NULL` (Lista de invocaciones de herramientas con estado, argumentos saneados y latencia)
- `verdict`: `JSON NULL` (Veredicto de clasificación devuelto por `classify_message`, si aplica)
- `error`: `TEXT NULL` (Detalle de error saneado y recortado a 1000 caracteres, si lo hubo)
- `model`: `VARCHAR(128) NOT NULL` (Identificador del modelo LLM utilizado)
- `latency_ms`: `INTEGER NOT NULL` (Latencia total de la ejecución en milisegundos)

## 4. Invariantes de Seguridad y Rendimiento

1. **Inferencia en Memoria:** La predicción y el pipeline NLP se ejecutan completamente en memoria RAM del proceso FastAPI (`<5 ms` por mensaje). La base de datos es para auditoría asíncrona y no bloquea el cálculo.
2. **Validación de Entradas:** Textos vacíos, con espacios en blanco o que superen los 2.000 caracteres son rechazados con código HTTP 422 antes de tocar el pipeline de NLP.
3. **Persistencia Transaccional:** Si la conexión a la base de datos se interrumpe, el endpoint de predicción sigue funcionando degradando con gracia el registro de auditoría.
