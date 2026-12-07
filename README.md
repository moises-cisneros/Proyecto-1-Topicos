# SMS Sentinel

> **Sistema Inteligente de Detección y Clasificación de Spam y Phishing en Mensajería SMS mediante NLP y Machine Learning.**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python Version](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688.svg)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/Frontend-React%20%2B%20TypeScript-61DAFB.svg)](https://reactjs.org/)
[![PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL-336791.svg)](https://www.postgresql.org/)

---

## 1. Visión General del Proyecto

**SMS Sentinel** es una plataforma integral diseñada para la detección, clasificación y auditoría en tiempo real de mensajes SMS fraudulentos (*smishing*) y no solicitados (*spam*), optimizada específicamente para textos en español.

El sistema resuelve el desafío de procesar mensajes breves, con lenguaje coloquial, errores ortográficos y vectores de ataque dinámicos (enlaces acortados, teléfonos de contacto, urgencia fabricada), integrando un pipeline modular de Procesamiento de Lenguaje Natural (NLP), modelos supervisados de Machine Learning y una interfaz de usuario explicable e interactiva.

---

## 2. Arquitectura del Sistema

El proyecto sigue una arquitectura desacoplada basada en microservicios contenerizados:

```
                      +-----------------------------+
                      |       Cliente / Web UI      |
                      |   React + TypeScript (3090) |
                      +--------------+--------------+
                                     |
                                     | REST (JSON)
                                     v
                      +-----------------------------+
                      |         API Gateway         |
                      |        FastAPI (8090)       |
                      +--------------+--------------+
                                     |
            +------------------------+------------------------+
            |                                                 |
            v                                                 v
+-----------------------+                         +-----------------------+
|  NLP & ML Pipeline    |                         |  Capa de Persistencia  |
|  - Preprocesamiento   |                         |  PostgreSQL (5439)    |
|  - Extracción TF-IDF  |                         |  - Auditoría de logs  |
|  - Clasificador Joblib|                         |  - Historial análisis |
+-----------------------+                         +-----------------------+
```

### Componentes Clave

1. **Frontend (React + Vite + TypeScript):** Interfaz analítica en puerto `3090` que ofrece:
   - Formulario de inferencia en tiempo real con indicador de nivel de riesgo.
   - Visor explicable paso a paso de las transformaciones del texto (NLP Debugger).
   - Panel de métricas con matrices de confusión y comparativas de rendimiento.
   - Historial de consultas auditadas.
2. **Backend de Inferencia (FastAPI):** Servicio REST en puerto `8090` con esquemas Pydantic, documentación interactiva OpenAPI/Swagger, y manejo estructurado de errores.
3. **Pipeline de NLP & Inferencia:** Serializado de forma atómica en un único `sklearn.pipeline.Pipeline` (`.joblib`), garantizando que la inferencia utilice exactamente la misma lógica de transformación que el entrenamiento.
4. **Base de Datos (PostgreSQL):** Instancia relacional en puerto `5439` para persistencia del historial de auditoría y predicciones.
5. **Agente Conversacional (FastAPI):** Microservicio independiente en `apps/agent/` (puerto `8091`) que implementa *Router + Especialistas*, *Tool Use* (`classify_message` contra `POST /predict`) y *Prompt Chaining* con auditoría en `agent_runs` y logs JSON. Véase `docs/informe_agente.md`.

---

## 3. Dataset y Protocolo de Preparación

El sistema se entrena y valida sobre un corpus real y representativo de mensajería SMS en español, estructurado bajo un protocolo de preparación determinista y auditable:

* **Repositorio y Enlace Oficial:** [`dbarbedillo/SMS_Spam_Multilingual_Collection_Dataset`](https://huggingface.co/datasets/dbarbedillo/SMS_Spam_Multilingual_Collection_Dataset) en la plataforma Hugging Face.
* **Origen Académico:** Derivado y traducido al español a partir del referente internacional *SMS Spam Collection Dataset*, compilado por Tiago A. Almeida y José María Gómez Hidalgo en el [UCI Machine Learning Repository](https://archive.ics.uci.edu/dataset/228/sms+spam+collection).
* **Licencia:** Abierta para fines académicos y de investigación (Creative Commons Attribution 4.0 / Public Domain).
* **Fuentes Adicionales en Español y Contexto Boliviano (`ml/data/sources.json`):**
  * `imc25` (`origin=real`, `CC BY 4.0`): corpus de smishing real en español (`python -m ml.scripts.download_sources --source imc25`, tope `1500`).
  * `tanaos` (`origin=synthetic`, `MIT`): muestra sintética de SMS en español (`python -m ml.scripts.download_sources --source tanaos`, tope `1000`).
  * `synthetic_bo` (`origin=synthetic`, `MIT`): generador determinista boliviano/LATAM con `random_state=42` (`python -m ml.scripts.generate_synthetic --random-state 42`, tope `800`).
* **Volumen Total:** 5.572 mensajes etiquetados en español sin valores nulos ni duplicados residuales.
  * **Comunicaciones Legítimas (`ham`):** 4.827 registros (86.63%)
  * **Comunicaciones Maliciosas (`spam`):** 745 registros (13.37%)

### Pasos de Preparación y Aislamiento de Datos

1. **Extracción y Descubrimiento de Fuentes:** Del corpus multilingüe se filtró la columna `text_es` (`ml/data/raw/sms_spanish.csv`). El script `ml/scripts/prepare_data.py` (ejecutable vía `pnpm data:prepare`) descubre automáticamente los adaptadores en `ml/scripts/sources/` (registrados en `ml/data/sources.json`) y normaliza todo al esquema estándar de 9 columnas (`ml/scripts/data_schema.py`).
2. **Limpieza y Deduplicación (`data_cleaning.py` y `data_dedup.py`):** Se decodifican entidades HTML, se mapean marcadores IMC25 (`<URL>`->`TOKEN_URL`, `<PHONE_NUMBER>`->`TOKEN_TEL`, `<DATE_TIME>`/numéricos->`TOKEN_NUM`), se descartan entidades de ruido (`<NAMED_ENTITY>`, `<LOCATION>`, `<NRP>`) y se eliminan duplicados exactos (5.572 -> 5.138) y cuasi-duplicados (5.101 únicos) asignando `group_key`.
3. **Partición Estratificada por Grupo y Determinista (80/20):** Mediante `StratifiedGroupKFold` (`n_splits=5`, `random_state=42`) se genera una partición sin fuga de grupos y se actualiza `ml/data/MANIFEST.md`:
   * **Entrenamiento (`ml/data/processed/train.csv`):** 4.080 muestras (3.573 `ham` [87.57%], 507 `spam` [12.43%]).
   * **Evaluación Holdout (`ml/data/processed/test.csv`):** 1.021 muestras (894 `ham` [87.56%], 127 `spam` [12.44%]).
4. **Prevención de Fuga de Datos (*No Data Leakage*):** El conjunto de prueba `test.csv` permanece estrictamente congelado y aislado: ningún paso de normalización, extracción de vocabulario TF-IDF o sintonía de hiperparámetros tiene visibilidad sobre él, utilizándose únicamente para la evaluación final en frío.

---

## 4. Pipeline de Procesamiento de Lenguaje Natural (NLP)

El pipeline de preprocesamiento se compone de 6 etapas deterministas y reproducibles:

```
[ Texto Crudo ]
       |
       v
(1) Normalización & Enmascaramiento Regex
    ├── URLs -> TOKEN_URL
    ├── Teléfonos -> TOKEN_TEL
    └── Montos/Números -> TOKEN_NUM
       |
       v
(2) Tokenización Limpia
       |
       v
(3) Filtrado de Stop Words con Preservación de Contexto
    └── Conservación selectiva de detonantes de urgencia ("urgente", "ya") y negaciones ("no", "sin")
       |
       v
(4) Normalización Morfológica Dual (Stemming vs. Lematización)
    ├── Snowball Stemmer: Reducción algorítmica de sufijos para máxima velocidad (inferencia < 2 ms en el mejor caso; peor caso de referencia ~5 ms)
    └── Lematización Canónica ES: Reducción flexiva a lema de diccionario ("bloquear", "ganar", "cuenta")
       |
       v
(5) Extracción de N-Gramas
    └── Unigramas + Bigramas (captura patrones como "cuenta bloqueada", "haga clic")
       |
       v
(6) Vectorización TF-IDF
    └── Ponderación sublineal (sublinear_tf=True), poda de vocabulario (min_df, max_features)
       |
       v
[ Vector de Características ] -> Modelo Predictivo
```

---

## 5. Modelos de Machine Learning y Evaluación

El sistema implementa y compara de forma empírica tres aproximaciones:

| Modelo | Rol | Justificación Técnica |
| :--- | :--- | :--- |
| **DummyClassifier** | Línea Base (*Baseline*) | Estrategia de clase mayoritaria (`most_frequent`) para medir el valor agregado real del modelado. |
| **Multinomial Naive Bayes** | Modelo Challenger | Alta efectividad con representaciones dispersas TF-IDF, baja latencia y robustez en textos breves. Alisado de Laplace $\alpha$. |
| **Regresión Logística** | Modelo Ganador (Producción) | Frontera de decisión lineal calibrada, interpretabilidad directa de coeficientes e hiperparámetro de regularización $C=50.0$. |

### Protocolo de Evaluación

- **Partición:** División estratificada 80/20 (`random_state=42`) manteniendo proporción `ham`/`spam`.
- **Validación Cruzada:** 5-Fold Stratified K-Fold sobre el conjunto de entrenamiento para la sintonía de hiperparámetros.
- **Métricas:** Matriz de Confusión, Precisión, Exhaustividad (Recall), F1-Score (clase spam y macro) y Tasa de Falsos Positivos (para prevenir el bloqueo de mensajes legítimos).
- **Diagnóstico de Errores:** Análisis cualitativo sistemático de Falsos Positivos y Falsos Negativos para identificar casos de borde y vocabulario no observado.

---

## 6. Referencia de Endpoints API

La API REST expone los siguientes puntos de entrada documentados y tipados con Pydantic v2:

| Método | Endpoint | Descripción |
| :--- | :--- | :--- |
| `POST` | `/predict` | Clasifica un mensaje SMS individual, retornando etiqueta, probabilidad calibrada y nivel de riesgo con persistencia inmutable en PostgreSQL. |
| `POST` | `/predict/batch` | Clasifica lotes de mensajes en formato JSON con sumario estadístico agregado. |
| `POST` | `/predict/batch/csv` | Ingesta masiva multipart/form-data de archivos CSV para auditorías de alto volumen. |
| `POST` | `/nlp/debug` | Retorna el desglose paso a paso de las 5 transformaciones de NLP y pesos de características TF-IDF para explicabilidad forense. |
| `GET` | `/metrics` | Retorna las métricas comparativas del benchmark (Dummy, Naive Bayes, Regresión Logística) y sintonización de hiperparámetros. |
| `GET` | `/history` | Consulta el registro histórico paginado (`limit`, `offset`) de clasificaciones auditadas en PostgreSQL. |
| `POST` | `/audit/{audit_id}/feedback` | Registra retroalimentación humana de analistas (Active Learning) para capturar falsos positivos o falsos negativos. |
| `GET` | `/health` | Chequeo de salud del servicio, disponibilidad de modelo en memoria RAM y conexión a la base de datos. |

---

## 7. Estructura del Repositorio

El proyecto sigue una arquitectura modular en monorepo (`apps/`, `packages/` y `ml/`) con desacoplamiento estricto:

```
SMS-Sentinel/
├── apps/
│   ├── api/                       # Paquete Microservicio REST API (FastAPI)
│   │   ├── database.py            # Conexión SQLAlchemy, connection pooling y degradación elegante
│   │   ├── models_db.py           # Modelo ORM MessageAudit para PostgreSQL
│   │   ├── schemas.py             # Esquemas Pydantic v2 (Input/Output estricto, HTTP 422)
│   │   ├── Dockerfile             # Imagen Docker para el backend
│   │   ├── requirements.txt       # Dependencias de producción de la API
│   │   └── main.py                # Aplicación FastAPI, ciclo de vida lifespan y rutas
│   └── web/                       # Paquete Frontend Web (React 18 + TypeScript + Vite)
│       ├── src/components/        # Componentes UI (MessageAnalyzer, NLPStepViewer, MetricsDashboard, BatchAnalyzer)
│       ├── src/services/          # Clientes API HTTP (Axios / Fetch)
│       ├── src/styles/tokens.css  # Tokens de diseño y paleta canónica
│       ├── nginx.conf             # Servidor Nginx para contenedor web
│       ├── Dockerfile             # Imagen Docker multi-stage para frontend
│       └── package.json           # Dependencias y scripts de Vite
├── packages/
│   └── pipeline/                  # Paquete Motor de NLP y Machine Learning
│       ├── nlp/                   # Preprocesamiento de texto en español
│       │   ├── normalizer.py      # Normalización y enmascaramiento regex (TOKEN_URL, TOKEN_TEL, TOKEN_NUM)
│       │   ├── stopwords_es.py    # Stop words con whitelist contextual de urgencia y negaciones
│       │   ├── tokenizer.py       # Tokenizador boundary-safe con fronteras de palabra (\b)
│       │   └── pipeline_builder.py# Ensamblador del Pipeline único de scikit-learn
│       └── models/                # Modelado predictivo y evaluación
│           ├── train.py           # Script unificado con 5-Fold Stratified CV, grid search y modo --fast
│           └── evaluate.py        # Generación de matriz de confusión, métricas y análisis de errores
├── resources/                     # Recursos desacoplados de la aplicación
│   ├── example/                   # Muestras CSV y JSON de prueba (cero datos hardcodeados en código)
│   │   ├── samples.json           # Ejemplos predeterminados de SMS legítimos y fraudulentos
│   │   └── batch_samples.csv      # Dataset de prueba para ingesta masiva CSV
│   └── mockups/                   # Mockups estáticos de diseño
├── ml/                            # Recursos de Machine Learning
│   ├── notebooks/                 # Experimentación reproducible y análisis
│   │   ├── 01_eda.ipynb           # Análisis exploratorio de datos, distribuciones y vocabulario
│   │   ├── 02_nlp_experiments.ipynb # Benchmarking: Stemming vs Lematización y N-gramas
│   │   └── 03_model_training.ipynb  # Ajuste de hiperparámetros, curvas y análisis de matrices
│   ├── data/                      # Almacenamiento local de datos
│   │   ├── raw/sms_spanish.csv    # Dataset fuente etiquetado en español (5.572 registros)
│   │   └── processed/             # Particiones estratificadas fijas (train.csv y test.csv 80/20)
│   ├── models/                    # Artefactos serializados generados
│   │   ├── spam_detector_pipeline.joblib # Pipeline reproducible empaquetado para producción
│   │   └── metrics.json           # Telemetría del benchmark de evaluación holdout
│   └── scripts/                   # Preparación de datos y generación del notebook EDA
│       ├── prepare_data.py        # Partición estratificada 80/20 (pnpm data:prepare)
│       └── generate_eda_notebook.py # Generador del notebook de EDA
├── docs/                          # Documentación formal e informes
│   ├── informe_tecnico.md         # Informe técnico completo del proyecto
│   ├── informe_agente.md          # Informe del agente, diagrama Mermaid, matriz e IA
│   ├── trazabilidad.md            # Matriz de trazabilidad de CA (HU-09 a HU-30)
│   ├── presentacion.md            # Diapositivas en formato Marp Markdown
│   ├── presentacion_sms_sentinel.pptx # Presentación corporativa PowerPoint (10 slides)
│   ├── presentacion_sms_sentinel_light.pptx # Deck tema claro con notas del orador
│   ├── presentacion_sms_sentinel_dark.pptx  # Deck tema oscuro con notas del orador
│   └── internal/                  # Especificaciones internas y rúbrica oficial (Proyecto_Integrador.md)
├── scripts/                       # Utilidades de automatización y runners DX
│   ├── generate_presentation.py  # Generador de diapositivas PPTX con python-pptx
│   ├── generate_presentation_visuals.py # Generador de visuales de alta resolución
│   ├── run_api.cjs                # Runner de API con resolución automática de .venv
│   └── run_python.cjs             # Runner universal de Python para scripts monorepo
├── tests/                         # Suite completa de pruebas automatizadas en pytest
├── docker-compose.yml             # Orquestación de contenedores (Web 3090, API 8090, DB 5439)
├── ARCHITECTURE.md                # Especificación técnica de arquitectura y paquetes
├── CONTRIBUCIONES.md              # Registro detallado de autoría y trazabilidad de commits
├── LICENSE                        # Licencia MIT
└── README.md                      # Documentación principal
```

---

## 8. Puesta en Marcha (Quickstart)

### Configuración de Variables de Entorno

Copiar la plantilla de configuración predeterminada con los puertos aislados:

```bash
cp .env.example .env
```

| Servicio | Puerto Host (Aislado) | Puerto Interno Contenedor | Descripción |
| :--- | :---: | :---: | :--- |
| **Frontend Web (React/Vite)** | `3090` | `80` | Interfaz gráfica con visor de NLP y telemetría de riesgo. |
| **Backend REST API (FastAPI)** | `8090` | `8000` | Inferencia de SMS, endpoints `/predict`, `/nlp/debug`, Swagger UI. |
| **Servicio Agente (FastAPI)** | `8091` | `8000` | Agente conversacional (`/agent/chat`, `/health`) con cliente LLM intercambiable. |
| **PostgreSQL** | `5439` | `5432` | Base de datos relacional para auditoría forense inmutable. |

---

### Opción A: Despliegue con Docker Compose (Recomendado)

Inicia todos los servicios con puertos mapeados, redes puente y healthchecks automatizados con un único comando:

```bash
# Iniciar servicios en segundo plano con reconstrucción
pnpm docker:up
# o directamente con Docker Compose:
docker compose up --build -d
```

- **Frontend Web UI:** [http://localhost:3090](http://localhost:3090)
- **API Swagger / OpenAPI:** [http://localhost:8090/docs](http://localhost:8090/docs)
- **Diagnóstico de Salud (/health):** [http://localhost:8090/health](http://localhost:8090/health)
- **Base de Datos PostgreSQL:** `localhost:5439`

Para consultar los logs o detener la infraestructura:

```bash
pnpm docker:logs     # Ver logs en vivo
pnpm docker:down     # Detener y remover contenedores
```

Los registros de auditoría del agente se almacenan en dos canales correlacionados por `run_id`:
- **PostgreSQL (`agent_runs`):** tabla relacional configurada mediante `AGENT_DATABASE_URL` con ruta, `message_chars`, `tool_calls`, `verdict`, `error`, `model` y `latency_ms`.
- **Logs JSON estructurados:** emitidos en salida estándar por `sms_sentinel.agent` (`apps/agent/logging_config.py`), una línea JSON por ejecución (incluyendo degradación automática con `db_error` si la base de datos no responde, sin claves ni textos mayores a 1000 caracteres).

---

### Opción B: Ejecución Local Monorepo (pnpm + Python)

Gracias a la centralización de scripts en el `package.json` raíz y el espacio de trabajo pnpm:

```bash
# 0. Instalar el pipeline como paquete (sin sys.path ni PYTHONPATH manual)
pip install -e .

# 1. Instalar dependencias web desde la raíz
pnpm install

# 2. Iniciar el frontend en desarrollo (puerto 3090)
pnpm dev

# 3. Iniciar el backend FastAPI en desarrollo (puerto 8090)
pnpm api:dev

# 3b. Iniciar el servicio Agente en desarrollo (puerto 8091)
uvicorn agent.main:app --app-dir apps --host 0.0.0.0 --port 8091

# 4. Preparar particiones estratificadas desde el dataset crudo
pnpm data:prepare

# 5. Reentrenar el modelo de Machine Learning y validar sobre el desafío
pnpm ml:train        # Entrenamiento completo con 5-Fold Stratified CV
node scripts/run_python.cjs packages/pipeline/models/train.py --threshold 0.4 # Entrenamiento con umbral calibrado (HU-30)
node scripts/run_python.cjs ml/scripts/evaluate_challenge.py --split dev --threshold 0.4 # Evaluar sobre challenge_dev
pnpm ml:train:fast   # Reentrenamiento rápido con CV real sobre hiperparámetros base (sin grid search)
pnpm ml:train:lemmatize # Ensayo con lematización canónica en español
python packages/pipeline/models/train.py --class-weight balanced --threshold 0.35 # Opciones de desbalance y umbral

# 6. Generar diapositivas corporativas de presentación (.pptx y .md)
pnpm slides:generate

# 7. Ejecutar la suite completa de pruebas automatizadas (Python, sin claves LLM)
pytest -m "not real_llm" --cov=packages/pipeline --cov=apps/api --cov=apps/agent

# 8. Pruebas de componentes de la web (Vitest + Testing Library)
pnpm --filter sms-sentinel-web test

# 9. Compilar la web (tsc + vite build)
pnpm build

# 10. Verificar consistencia de docs, trazabilidad de criterios y contribuciones
python scripts/check_docs.py
python scripts/verify_contributions.py
docker compose config -q
```

Los tokens de diseño viven en `apps/web/src/styles/tokens.css` y se validan con `tests/test_design_tokens.py` (contraste WCAG 2.1 AA, sin degradados y movimiento de hasta 150 ms). Los componentes de `apps/web/src/components/ui/` provienen de shadcn/ui y de la sección 5 de `apps/web/DESIGN.md`.

### Variables de Entorno

Se definen en `.env` (plantilla: `.env.example`) y se pasan a los contenedores con `docker-compose.yml`. La lista oficial vive en `scripts/contract_map.py` y `tests/test_contracts.py` verifica que no falte ninguna.

| Variable | Uso |
| --- | --- |
| `DATABASE_URL`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` | Conexión a PostgreSQL de la API de clasificación |
| `LLM_BASE_URL`, `LLM_MODEL` (obligatorias), `LLM_API_KEY` | Cliente del modelo de lenguaje del agente. Si falta alguna obligatoria, el agente no arranca (`ConfigError`) |
| `LLM_JSON_MODE`, `LLM_REASONING_EFFORT` (opcionales) | `false`, `off`, `0`, `no` o `none` desactivan `response_format` y el razonamiento del modelo, respectivamente. En `LLM_REASONING_EFFORT`, un valor distinto de `minimal`, `low`, `medium` o `high` detiene el arranque con `ConfigError` |
| `PREDICT_BASE_URL` | URL de `POST /predict` que consume el agente. El código del agente no tiene valor por defecto (sin ella no arranca), pero `docker-compose.yml` la completa con `http://api:8000` dentro de la red de Docker. En ejecución local hay que definirla |
| `AGENT_DATABASE_URL` | Base de datos de auditoría de ejecuciones del agente. Opcional: sin ella el agente no guarda en `agent_runs`. Debe usar el puerto `5439` y la misma contraseña que `DB_PASSWORD` |
| `VITE_AGENT_BASE_URL` | URL del servicio del agente usada por la web. El código de la web no tiene valor por defecto: si está vacía, las llamadas al agente fallan y la consola del navegador lo indica. Solo la compilación con Docker (`docker-compose.yml` y `apps/web/Dockerfile`) la completa con `http://localhost:8091` |
| `API_PROXY_TARGET` | Destino del proxy `/api` del servidor de desarrollo y de `vite preview` (por ejemplo `http://localhost:8090`). Sin ella no se configura ningún proxy: las llamadas a `/api` fallan y Vite lo avisa en consola al arrancar en modo desarrollo. No afecta a `pnpm build` ni a Docker |
| `LATENCY_SLACK` | Solo para `tests/test_inference_latency.py`, que mide tiempo real. Multiplica sus umbrales (2 ms y 5 ms); `LATENCY_SLACK=2` los duplica en máquinas lentas o con carga. Por defecto `1.0` |

La contraseña de PostgreSQL se fija al inicializar el volumen: si cambias `DB_PASSWORD` después, recrea el volumen con `docker compose down -v db`.

### Ejemplo de uso del agente (`POST /agent/chat`)

```bash
curl -X POST http://localhost:8091/agent/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Analiza este SMS: Ganaste un premio, entra a http://bit.ly/x", "history": []}'
```

### Comparación de modelos LLM del agente

La comparación reproducible entre Workers AI y Ollama sobre 20 solicitudes fijas se ejecuta con:

```bash
node scripts/run_python.cjs -m agent.bench.compare_models
pytest -m real_llm tests/agent/test_agent_bench.py -v
```

Los resultados y la justificación del valor por defecto de `LLM_MODEL` se registran en [docs/evidence/llm_comparison.md](docs/evidence/llm_comparison.md).

### Reproducir la matriz de cinco pruebas del agente

La matriz verifica las rutas `analyze` (con el modelo `.joblib` real), `question`, `missing_info`, `out_of_scope` y `tool_error` (servicio de predicción detenido) y guarda la evidencia en `docs/evidence/agent_matrix.json`:

```bash
# Corrida automatizada en memoria (LLM simulado + API/.joblib/SQLite reales)
pytest tests/agent/test_agent_matrix.py -m "not real_llm"
python scripts/run_agent_matrix.py --mode inprocess

# Corrida manual contra servicios y LLM reales (puerto 8091)
python scripts/run_agent_matrix.py --mode live --agent-url http://localhost:8091 \
  --stop-predict-cmd "docker compose stop api" \
  --start-predict-cmd "docker compose start api"
pytest tests/agent/test_agent_matrix.py -m real_llm
```

---

## 9. Presentación Ejecutiva y Diapositivas

El proyecto incluye diapositivas profesionales en formato panorámico 16:9 generadas mediante código determinista automatizado:

- **Presentación PowerPoint (.pptx):** [docs/presentacion_sms_sentinel.pptx](docs/presentacion_sms_sentinel.pptx) (10 diapositivas corporativas con métricas, diagramas de arquitectura, visuales de explicabilidad y tabla de benchmarking).
- **Variantes de Tema Dual (.pptx):**
  - Tema Claro: [docs/presentacion_sms_sentinel_light.pptx](docs/presentacion_sms_sentinel_light.pptx) (con notas detalladas del orador para cada diapositiva).
  - Tema Oscuro: [docs/presentacion_sms_sentinel_dark.pptx](docs/presentacion_sms_sentinel_dark.pptx) (con notas detalladas del orador para cada diapositiva).
- **Presentación Marp Markdown (.md):** [docs/presentacion.md](docs/presentacion.md) (previsualizable y exportable a PDF/HTML directamente en Visual Studio Code con la extensión Marp).
- **Script Generador:** `scripts/generate_presentation.py` (`pnpm slides:generate`).

---

## 10. Ensayos de Reconfiguración y Sensibilidad de Parámetros en Vivo

La arquitectura modular permite modificar parámetros del pipeline y verificar el cambio en inferencia en menos de 2 minutos sin romper contratos de API:

1. **Ajuste Léxico de Stop Words:**
   - Modificar o incorporar términos en `packages/pipeline/nlp/stopwords_es.py`.
   - Ejecutar `pnpm ml:train:fast`.
   - El artefacto `.joblib` se actualiza de forma atómica y `/nlp/debug` refleja la nueva segmentación en tiempo real.
2. **Modificación de N-Gramas:**
   - Alternar entre unigramas `(1, 1)` y bigramas `(1, 2)` en `packages/pipeline/nlp/pipeline_builder.py` para analizar la variación de dimensionalidad del vocabulario TF-IDF.
3. **Calibración de Umbrales de Riesgo:**
   - Ajustar los umbrales de decisión (`0.35` y `0.50`) en `apps/api/main.py` para adaptar la sensibilidad del semáforo de riesgo ante escenarios de alta sospecha.
4. **Verificación Automatizada de Sensibilidad:**
   - Ejecutar la suite dedicada:

     ```bash
     pytest tests/test_live_reconfiguration.py -v
     ```

---

## 11. Calidad de Código y Estándares de Contribución

- **Commits Convencionales:** Se adhiere rigurosamente al estándar [Conventional Commits](https://www.conventionalcommits.org/) (`feat:`, `fix:`, `docs:`, `test:`, `refactor:`).
- **Identidad de Autor:** 100% de los commits y registros de Git atribuidos al autor humano configurado (`moises-cisneros` / `moisescisnerosdl@gmail.com`).
- **Pipeline Determinista:** Semillas fijadas a `random_state=42` en todas las etapas estocásticas y particiones 80/20.
- **Validación Automática:** Scripts de validación previa disponibles en `scripts/pre_commit_check.ps1`.
- **Trazabilidad:** Archivo [CONTRIBUCIONES.md](CONTRIBUCIONES.md) sincronizado con el historial de commits.

---

## 12. Declaración de Cumplimiento de la Consigna y Asistencia de IA

Conforme a las directrices de la Sección 10 de la consigna oficial del Proyecto Integrador (*Proyecto_Integrador.md*):

* **Autoría y Responsabilidad Técnica:** La concepción de la arquitectura, diseño del pipeline de NLP, selección matemática de modelos de machine learning, implementación de endpoints en FastAPI y desarrollo de la consola React han sido dirigidos y validados integralmente por el autor (`moises-cisneros`).
* **Uso de Asistentes de IA:** Se utilizaron modelos de lenguaje (LLMs) como herramientas de aceleración y pair-programming para scaffolding de código, generación de pruebas unitarias exhaustivas y asistencia en redacción documental. Todo el código resultante ha sido auditado, probado y es enteramente explicable y modificable por el autor en la defensa oral y modificación en vivo.

---

## 13. Licencia

Este proyecto está distribuido bajo la licencia **MIT**. Consulte el archivo [LICENSE](LICENSE) para obtener más detalles.
