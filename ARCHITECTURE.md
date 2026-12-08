# Arquitectura de Software y Especificación Técnica (ARCHITECTURE.md)

## 1. Organización del Monorepo (apps/ y packages/)

El sistema se estructura bajo una arquitectura modular limpia compuesta por **tres aplicaciones desplegables en `apps/` (web, api, agent) y un paquete compartido en `packages/` (pipeline)**, garantizando desacoplamiento estricto de responsabilidades, alta cohesión y testeabilidad independiente:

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
        DB["PostgreSQL 15 (Puerto 5439)"]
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

| Endpoint | Propósito | Handler | Modelo de respuesta | Función web | Estado |
| --- | --- | --- | --- | --- | --- |
| `GET /health` | Disponibilidad del modelo en memoria y de la base de datos | `health_check` | `HealthResponse` | `checkHealth` | implemented |
| `POST /predict` | Clasifica un SMS (etiqueta, probabilidad, riesgo y tokens) y lo audita | `predict_single` | `PredictionResponse` | `predictMessage` | implemented |
| `POST /predict/batch` | Clasifica de 1 a 500 mensajes en JSON con resumen agregado | `predict_batch_json` | `BatchResponse` | `predictBatchJson` | implemented |
| `POST /predict/batch/csv` | Clasifica un CSV (columna `text`; se procesan hasta 1.000 filas) | `predict_batch_csv` | `BatchResponse` | `predictBatchCsv` | implemented |
| `POST /nlp/debug` | Muestra cada etapa del procesamiento NLP y los pesos TF-IDF | `debug_nlp_pipeline` | `NLPDebugResponse` | `debugNLP` | implemented |
| `GET /history` | Historial paginado (`limit`, `offset`) de clasificaciones auditadas | `get_history` | `HistoryResponse` | `getHistory` | implemented |
| `GET /metrics` | Métricas del benchmark y de la sintonía de hiperparámetros | `get_metrics` | `MetricsResponse` | `getMetrics` | implemented |
| `POST /agent/chat` (agente) | Conversación con el agente | `agent_chat` | `AgentChatResponse` | `sendAgentMessage` | implemented |
| `GET /health` (agente) | Disponibilidad del agente y de `/predict` | `agent_health` | `AgentHealthResponse` | (no se consume en la web) | implemented |

* **Esquemas del agente:** `apps/agent/schemas.py` y `apps/web/src/services/agentTypes.ts` (`AgentRoute`: `analyze`, `question`, `missing_info`, `out_of_scope`, `tool_error`, `fallback`).
* **Límites:** `MAX_MESSAGE_CHARS = 1000`, `MAX_HISTORY_TURNS = 6`, `MAX_TOOL_CALLS = 2`, `TOOL_TIMEOUT_S = 5`, `LLM_TIMEOUT_S = 20` (`apps/agent/limits.py`; la web usa `AGENT_MAX_CHARS` y `AGENT_MAX_HISTORY`).
* **Puertos** (`apps/agent/ports.py`): `LLMClient.complete`, `ToolRunner.run`, `RunRecorder.record` y `AgentService.handle`, con dobles de prueba en `tests/agent/fakes.py`.
* **Herramientas del agente** (`apps/agent/tools/`): `classify_message` (`classify.py`) invoca `POST /predict` con timeout de `TOOL_TIMEOUT_S` (5 s) y construye `Verdict` directamente desde la respuesta del clasificador; `ClassifyToolRunner` (`registry.py`) implementa `ToolRunner` con lista blanca (`ALLOWED_TOOLS = {"classify_message"}`), validación de subcadena literal de `message_to_analyze` y límite de `MAX_TOOL_CALLS` (2) por solicitud.
* **Contrato de datos:** `ml/scripts/data_schema.py` (columnas, etiquetas, orígenes y particiones).

### Flujo y Patrones del Agente (`apps/agent/`)

`RouterAgentService` (`apps/agent/service.py`) implementa `AgentService` combinando **Router + Especialistas**, **Tool Use** y **Prompt Chaining** (`apps/agent/router.py`, `apps/agent/chain.py`, `apps/agent/prompts/`):

1. **Clasificación de intención (`IntentRouter`):** invoca al LLM en modo JSON (`json_mode=True`) con hasta un reintento ante JSON inválido; si persiste el error, enruta a `fallback`.
2. **Despacho por ruta:**
   * `analyze`: extrae el texto del SMS (si está vacío, degrada a `missing_info`), invoca `ToolRunner.run("classify_message", ...)` y, si tiene éxito, encadena al especialista de análisis delimitando el SMS en `<sms_data>...</sms_data>` como dato no confiable (el veredicto del clasificador nunca se sobreescribe). Si la herramienta falla o expira, devuelve `tool_error` con respuesta fija y sin segunda llamada al LLM.
   * `question`: responde mediante el especialista de preguntas sin invocar herramientas.
   * `missing_info` / `out_of_scope` / `fallback`: devuelven respuestas acotadas sin invocar herramientas.
3. **Historial y trazabilidad:** acota el historial a `MAX_HISTORY_TURNS = 6` turnos (mapeando `agent` -> `assistant`) y registra cada ejecución en `RunRecorder`.
4. **Composición (`apps/agent/composition.py`):** `build_default_app()` y `build_default_service()` ensamblan `RouterAgentService` con `OpenAILLMClient`, `ClassifyToolRunner` y `DbRunRecorder` a partir de `AgentConfig.from_env()` y `AGENT_DATABASE_URL`, y `apps/agent/main.py` expone la aplicación resultante al arrancar. La configuración es 100 % por entorno y falla al arrancar (`ConfigError`) si faltan `LLM_BASE_URL`, `LLM_MODEL` o `PREDICT_BASE_URL`; el código no define endpoints por defecto (dentro de Docker, `docker-compose.yml` fija `PREDICT_BASE_URL=http://api:8000` y `AGENT_DATABASE_URL` hacia `db:5432` e ignora los valores de `.env`, que son para correr los servicios en local). `AGENT_DATABASE_URL` es opcional: sin ella (o si la conexión falla) el agente sigue respondiendo y solo emite el log JSON, sin guardar en `agent_runs`. La persistencia requiere `sqlalchemy` y `psycopg[binary]` (`apps/agent/requirements.txt`).

### Especificación de Aplicaciones y Paquetes

1. **`apps/web/` (Paquete Frontend):**
   * Consola visual de ciberseguridad construida en React 18, Vite, TypeScript y Tailwind CSS.
   * Escáner individual, ingesta masiva por lotes CSV, calibración de umbrales (Threshold Tuning 20-80%) y visor forense de explicabilidad paso a paso (`/nlp/debug`).
   * Cero cadenas de texto hardcodeadas: los ejemplos de prueba residen en `resources/example/samples.json`.

2. **`apps/api/` (Paquete Microservicio REST API):**
   * Servicio asíncrono FastAPI con ciclo de vida `lifespan` que mantiene el modelo serializado en memoria para inferencia en `< 5 ms`.
   * Estructura modular por responsabilidad:
     * `main.py`: creación de la app FastAPI, CORS, `lifespan` y registro de routers.
     * `config.py`: rutas de artefactos, variables de entorno y resolución de rutas (`resolve_path`).
     * `services/inference.py`: carga de modelo/métricas, `run_single_inference`, `compute_risk_level` y `extract_detected_tokens`.
     * `services/fast_scorer.py`: ruta rápida de puntuación (TF-IDF sublineal + regresión logística binaria) con salida idéntica a `Pipeline.predict`/`predict_proba`. Se cachea por pipeline cargado y se reconstruye si el pipeline se reajusta; otros pipelines usan la ruta estándar de scikit-learn.
     * `routers/`: endpoints separados en `health.py` (`/`, `/health`), `predict.py` (`/predict`, `/predict/batch`, `/predict/batch/csv`), `nlp.py` (`/nlp/debug`), `history.py` (`/history`) y `metrics.py` (`/metrics`).
     * `schemas.py`, `database.py` y `models_db.py`: contratos Pydantic v2 y persistencia transaccional en PostgreSQL (puerto 5439) con degradación elegante.

3. **`apps/agent/` (Servicio Agente):** FastAPI en el puerto `8091` con `POST /agent/chat` y `GET /health`. Consume `POST /predict` por HTTP, de modo que su fallo se aísla del resto. Estructura: `service.py` (flujo), `router.py` y `chain.py` (patrones), `prompts/`, `tools/`, `storage/` (auditoría `agent_runs`), `limits.py`, `ports.py` y `composition.py`. El detalle del flujo y de los límites está en "Flujo y Patrones del Agente" (sección 1.1).

4. **`packages/pipeline/` (Paquete NLP & ML Engine):**
   * **`pipeline.nlp`**: Normalización con tokens sintéticos (`TOKEN_URL`, `TOKEN_TEL`, `TOKEN_NUM`), tokenización boundary-safe, stopwords con whitelist contextual y motor morfológico dual (Snowball Stemming y Lematización canónica en español).
   * **`pipeline.models`**: Entrenamiento determinista, optimización con 5-Fold Stratified Cross-Validation, evaluación con métricas por clase y exportación atómica a `.joblib` y `metrics.json`.
   * Principio de Pipeline Único: el preprocesamiento está encapsulado en `sklearn.pipeline.Pipeline`; el backend nunca reimplementa transformaciones manuales.

### Validación E2E (`e2e/`) y Examen de Desempeño (`ml/data/exam/`)

* **`e2e/` (Suite Playwright):** Pruebas de extremo a extremo sobre la aplicación real levantada en Docker (`web :3090`, `api :8090`, `agent :8091`, `postgres :5439`), configuradas en `playwright.config.ts` (`E2E_BASE_URL`, `E2E_API_URL`, `E2E_AGENT_URL`). Cubre navegación, analizador individual y NLP, carga por lotes CSV, métricas, historial, chat del agente, contratos HTTP y los casos `demo` del examen en la interfaz.
* **`ml/data/exam/` (Conjunto de Examen):** Dataset independiente en español LATAM (`exam_model.csv`, `exam_agent.json` y `thresholds.json`), sin solapamiento con `train`/`test`/`challenge` y dividido en subconjuntos `exam` y `demo`. Se ejecuta con `scripts/run_exam.py` (`pnpm exam` / `pnpm exam:demo`) e imprime un resumen; con `--output-dir` escribe además el reporte en JSON y Markdown.

## 2. Aislamiento de Red y Puertos de Docker Compose

| Servicio | Contenedor | Host (Local) | Variable de Entorno | Descripción |
| :--- | :---: | :---: | :--- | :--- |
| **web** | `80` | **`3090`** | `VITE_API_BASE_URL` (por defecto `/api`) y `VITE_AGENT_BASE_URL` (por defecto `http://localhost:8091`), fijadas al compilar | Servidor Nginx con compilado estático de React |
| **api** | `8000` | **`8090`** | `DB_USER`, `DB_PASSWORD`, `DB_HOST=db`, `DB_PORT=5432`, `DB_NAME` (la API arma la URL y codifica las credenciales) | API REST asíncrona FastAPI |
| **agent** | `8000` | **`8091`** | `LLM_BASE_URL`, `LLM_MODEL`, `PREDICT_BASE_URL` (obligatorias en el código; Compose fija `PREDICT_BASE_URL=http://api:8000`), `AGENT_DATABASE_URL` (opcional; Compose la fija hacia `db:5432`) | Servicio independiente de agente conversacional FastAPI |
| **db** | `5432` | **`5439`** | `POSTGRES_DB=sms_sentinel_db` | Motor PostgreSQL con volumen `sms_sentinel_postgres_data` |

La contraseña de PostgreSQL se fija al inicializar el volumen. Si cambia `DB_PASSWORD` después, hay que recrear el volumen (`docker compose down -v db`) o la autenticación falla. En el contenedor del agente, Compose fija `AGENT_DATABASE_URL=postgresql://db:5432/<DB_NAME>` sin credenciales y pasa `DB_USER` y `DB_PASSWORD` como `PGUSER` y `PGPASSWORD`, que el driver de PostgreSQL lee del entorno; así una contraseña con `@`, `:`, `/` o `#` no rompe la URL. La `AGENT_DATABASE_URL` de `.env` solo se usa al correr el agente en local y debe apuntar al puerto publicado del host (`5439`).

## 3. Modelo de Datos Relacional (PostgreSQL)

### Tabla: `message_audits`

* `id`: `INTEGER PRIMARY KEY` (autoincremental)
* `created_at`: `TIMESTAMP WITH TIME ZONE NOT NULL` (fecha de la clasificación)
* `message_text`: `VARCHAR(1000) NOT NULL`
* `prediction`: `VARCHAR(10) NOT NULL` (`ham` o `spam`)
* `probability_spam`: `FLOAT NOT NULL`
* `probability_ham`: `FLOAT NOT NULL`
* `risk_level`: `VARCHAR(20) NOT NULL` (`BAJO`, `MEDIO`, `CRÍTICO`)
* `detected_tokens`: `JSON NOT NULL` (tokens clave encontrados, como `TOKEN_URL`)
* `latency_ms`: `FLOAT NOT NULL` (latencia de la inferencia)

Los niveles de riesgo salen de `compute_risk_level` (`apps/api/services/inference.py`): `CRÍTICO` desde 0,75 de probabilidad de spam, `MEDIO` desde 0,40 y `BAJO` por debajo.

### Tabla: `agent_runs`

* `run_id`: `VARCHAR(128) PRIMARY KEY` (Identificador único de la ejecución del agente)
* `created_at`: `TIMESTAMP WITH TIME ZONE NOT NULL` (Marca de tiempo UTC de la ejecución)
* `route`: `VARCHAR(32) NOT NULL` (`analyze`, `question`, `missing_info`, `out_of_scope`, `tool_error`, `fallback`)
* `message_chars`: `INTEGER NOT NULL` (Longitud en caracteres del mensaje del usuario, sin almacenar texto completo si excede `MAX_MESSAGE_CHARS`)
* `tool_calls`: `JSON NOT NULL` (Lista de invocaciones de herramientas con estado, argumentos saneados y latencia)
* `verdict`: `JSON NULL` (Veredicto de clasificación devuelto por `classify_message`, si aplica)
* `error`: `TEXT NULL` (Detalle de error saneado y recortado a 1000 caracteres, si lo hubo)
* `model`: `VARCHAR(128) NOT NULL` (Identificador del modelo LLM utilizado)
* `latency_ms`: `INTEGER NOT NULL` (Latencia total de la ejecución en milisegundos)

## 4. Invariantes de Seguridad y Rendimiento

1. **Inferencia en Memoria:** La predicción y el pipeline NLP se ejecutan completamente en memoria RAM del proceso FastAPI (`<5 ms` por mensaje). La base de datos es para auditoría asíncrona y no bloquea el cálculo.
2. **Validación de Entradas:** Textos vacíos, con solo espacios o que superen los 1.000 caracteres son rechazados con código HTTP 422 antes de tocar el pipeline de NLP.
3. **Persistencia Transaccional:** Si la conexión a la base de datos se interrumpe, el endpoint de predicción sigue funcionando degradando con gracia el registro de auditoría.
