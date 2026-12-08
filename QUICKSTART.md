# Guía de Ejecución y Reproducción (QUICKSTART)

Pasos para clonar el repositorio y repetir lo que describen los documentos: instalar, configurar, levantar los servicios, preparar los datos, entrenar, evaluar, usar el agente y verificar. Los comandos se ejecutan desde la raíz del repositorio.

| Si quiere... | Vaya a |
| :--- | :--- |
| Ver el sistema funcionando lo antes posible | [1](#1-requisitos), [2](#2-instalación), [3](#3-configuración-env) y [4](#4-levantar-los-servicios) |
| Reproducir el modelo y sus métricas | [5. Datos](#5-datos) y [6. Entrenamiento y evaluación](#6-entrenamiento-y-evaluación) |
| Probar el agente y sus evidencias | [7. Uso](#7-uso) y [8. Agente: benchmark y matriz](#8-agente-benchmark-y-matriz) |
| Comprobar que todo funciona | [9. Pruebas y verificaciones](#9-pruebas-y-verificaciones) |

---

## 1. Requisitos

| Herramienta | Versión | Para qué |
| :--- | :--- | :--- |
| Git | cualquiera reciente | Clonar el repositorio |
| Python | 3.12 o superior (`pyproject.toml`) | API, agente, pipeline y pruebas |
| Node.js y pnpm | Node 20 o superior, pnpm 9 o superior | Web y scripts del monorepo |
| Docker y Docker Compose | opcional | Levantar todo con un comando |
| Un proveedor de modelo de lenguaje | ver [3.2](#32-proveedor-del-modelo-de-lenguaje) | Solo para el agente |

En Windows, `scripts/setup_check.ps1` comprueba qué herramientas están instaladas.

## 2. Instalación

```bash
git clone https://github.com/moises-cisneros/Proyecto-Topicos
cd Proyecto-Topicos

# Crea .env desde .env.example (si no existe), crea .venv e instala las dependencias de Python
# (requirements.txt, apps/api/requirements.txt y apps/agent/requirements.txt)
pnpm setup:env

# Activar el entorno virtual
source .venv/bin/activate        # Linux / macOS
.venv\Scripts\activate           # Windows

# Dependencias de la web
pnpm install
```

`requirements.txt` instala el pipeline como paquete editable (`-e .`), por lo que no hace falta tocar `PYTHONPATH`. Los scripts `pnpm` usan `scripts/run_python.cjs`, que busca el intérprete de `.venv` automáticamente.

## 3. Configuración (`.env`)

`.env.example` es la plantilla. `pnpm setup:env` la copia a `.env` si este no existe.

### 3.1 Variables

| Variable | Obligatoria | Uso |
| :--- | :---: | :--- |
| `DATABASE_URL` o `DB_USER`, `DB_PASSWORD`, `DB_NAME` | No | PostgreSQL de la API. Sin base de datos, la API sigue clasificando y no guarda el historial. Con las variables `DB_*`, la API codifica usuario y contraseña al armar la URL; en `DATABASE_URL` hay que escribirlos ya codificados (por ejemplo `@` como `%40`) |
| `LLM_BASE_URL`, `LLM_MODEL` | Sí, para el agente | Endpoint compatible con OpenAI y modelo. Sin ellas el agente no arranca (`ConfigError`) |
| `LLM_API_KEY` | Según proveedor | Clave del proveedor (Workers AI la necesita; Ollama y LM Studio no) |
| `LLM_JSON_MODE` | No | `false`, `off`, `0`, `no` o `none` omiten `response_format`. Necesario con LM Studio, que rechaza `json_object` |
| `LLM_REASONING_EFFORT` | No | `false`, `off`, `0`, `no` o `none` envían `reasoning_effort: "none"` y desactivan el razonamiento (necesario con `google/gemma-4-e2b`). `minimal`, `low`, `medium` o `high` se envían tal cual. Vacía no envía nada. Cualquier otro valor detiene el arranque con `ConfigError` |
| `PREDICT_BASE_URL` | Sí, para el agente | URL de la API de clasificación. En local, `http://localhost:8090`. Docker Compose ignora este valor y usa `http://api:8000` |
| `AGENT_DATABASE_URL` | No | Guarda cada ejecución del agente en `agent_runs`. En local, debe apuntar al puerto `5439` con la contraseña de `DB_PASSWORD`. Docker Compose ignora este valor: usa `db:5432` sin credenciales en la URL y pasa usuario y contraseña en `PGUSER` y `PGPASSWORD` |
| `VITE_AGENT_BASE_URL` | Sí, para la pestaña del agente | URL del agente que usa la web (`http://localhost:8091`). La compilación con Docker la completa sola |
| `API_PROXY_TARGET` | Sí, para `pnpm dev` | Destino del proxy `/api` de Vite (`http://localhost:8090`) |
| `LATENCY_SLACK` | No | Multiplica los umbrales de `tests/test_inference_latency.py` en equipos lentos (por ejemplo `2`) |

La lista oficial de variables está en `scripts/contract_map.py` y `tests/test_contracts.py` comprueba que existan en `.env.example`, `docker-compose.yml` y el README.

### 3.2 Proveedor del modelo de lenguaje

El agente funciona con cualquier servidor compatible con `/chat/completions` de OpenAI. Estos son los tres medidos en [`docs/evidence/llm_comparison.md`](docs/evidence/llm_comparison.md):

| Proveedor | `LLM_BASE_URL` | `LLM_MODEL` | Variables extra |
| :--- | :--- | :--- | :--- |
| Cloudflare Workers AI | `https://api.cloudflare.com/client/v4/accounts/<ACCOUNT_ID>/ai/v1` | `@cf/mistralai/mistral-small-3.1-24b-instruct` | `LLM_API_KEY=<token de Workers AI>` |
| Ollama (local) | `http://localhost:11434/v1` | `qwen2.5:7b-instruct` (`ollama pull qwen2.5:7b-instruct`) | Ninguna |
| LM Studio (local) | `http://127.0.0.1:1234/v1` | `google/gemma-4-e2b` | `LLM_JSON_MODE=off` y `LLM_REASONING_EFFORT=false` |

Si el agente corre en Docker y el modelo en el mismo equipo (Ollama o LM Studio), `localhost` apunta al contenedor, no al equipo. Con Docker Desktop se usa `host.docker.internal` en lugar de `localhost`.

## 4. Levantar los servicios

### Opción A: Docker Compose

```bash
pnpm docker:up        # docker compose up --build -d
pnpm docker:logs      # ver logs
pnpm docker:down      # detener
```

### Opción B: local (una terminal por servicio)

```bash
pnpm api:dev                                                     # API en 8090
uvicorn agent.main:app --app-dir apps --host 0.0.0.0 --port 8091 # agente en 8091
pnpm dev                                                         # web en 3090
```

La opción B no levanta PostgreSQL: la API funciona sin él y no guarda historial. Para tenerlo, `docker compose up -d db`.

### Direcciones

| Servicio | URL |
| :--- | :--- |
| Web | <http://localhost:3090> |
| API (Swagger) | <http://localhost:8090/docs> |
| Salud de la API | <http://localhost:8090/health> |
| Salud del agente | <http://localhost:8091/health> |
| PostgreSQL | `localhost:5439` |

La contraseña de PostgreSQL se fija al crear el volumen. Si cambia `DB_PASSWORD` después, recree el volumen con `docker compose down -v db`.

## 5. Datos

El repositorio ya incluye los datos procesados (`ml/data/processed/`) y los conjuntos de desafío (`ml/data/challenge/`). Estos pasos solo hacen falta para regenerarlos. El inventario y los recuentos están en [`ml/data/MANIFEST.md`](ml/data/MANIFEST.md).

```bash
# 1. Descargar las fuentes registradas en ml/data/sources.json (opcional)
node scripts/run_python.cjs -m ml.scripts.download_sources --source imc25
node scripts/run_python.cjs -m ml.scripts.download_sources --source tanaos

# 2. Generar los sintéticos bolivianos (determinista)
node scripts/run_python.cjs -m ml.scripts.generate_synthetic --random-state 42

# 3. Limpiar, deduplicar y particionar 80/20 (StratifiedGroupKFold, random_state=42)
pnpm data:prepare
```

`pnpm data:prepare` reescribe `ml/data/processed/train.csv` y `test.csv`; con los mismos datos de entrada produce los mismos archivos (4.266 filas de entrenamiento y 1.067 de prueba).

## 6. Entrenamiento y evaluación

El entrenamiento compara DummyClassifier, Multinomial Naive Bayes y Regresión Logística con validación cruzada estratificada de 5 particiones, evalúa en `test.csv` y escribe `ml/models/spam_detector_pipeline.joblib` y `ml/models/metrics.json`.

```bash
# Reproducir el modelo publicado (metrics.json: stemming, sin class_weight, umbral 0.4)
node scripts/run_python.cjs packages/pipeline/models/train.py --threshold 0.4

# Variantes
pnpm ml:train            # igual, con el umbral por defecto 0.5
pnpm ml:train:fast       # sin búsqueda de hiperparámetros, para ensayos rápidos
pnpm ml:train:lemmatize  # lematización en lugar de stemming
node scripts/run_python.cjs packages/pipeline/models/train.py --class-weight balanced --threshold 0.35
```

Opciones de `train.py`: `--cv` (particiones, 5), `--seed` (42), `--fast`, `--morphology stemming|lemmatization|none`, `--class-weight balanced|none` y `--threshold`.

**Evaluación sobre los conjuntos de desafío** (mensajes escritos a mano, fuera del entrenamiento):

```bash
pnpm ml:evaluate                                   # dev y final con umbral 0.5
pnpm ml:evaluate --threshold 0.4 --split dev       # umbral del modelo publicado, solo dev
pnpm ml:evaluate --json                            # salida JSON
```

Las métricas de prueba, la comparación entre modelos y el análisis de errores están en el [informe técnico](docs/informe_tecnico.md).

## 7. Uso

- **Web:** <http://localhost:3090>. Incluye el analizador, el visor paso a paso del procesamiento NLP, la carga por lotes CSV, las métricas, el historial y la pestaña del agente. Los ejemplos están en `resources/example/`.
- **API:**

  ```bash
  curl -X POST http://localhost:8090/predict \
    -H "Content-Type: application/json" \
    -d '{"text": "URGENTE: su cuenta fue bloqueada, ingrese a http://banco-alerta.com"}'
  ```

  Todos los endpoints están en [ARCHITECTURE.md](ARCHITECTURE.md#11-contrato-compartido) y en Swagger (`/docs`).
- **Agente:**

  ```bash
  curl -X POST http://localhost:8091/agent/chat \
    -H "Content-Type: application/json" \
    -d '{"message": "Analiza este SMS: Ganaste un premio, entra a http://bit.ly/x", "history": []}'
  ```

## 8. Agente: benchmark y matriz

**Benchmark de modelos** (20 solicitudes fijas al router). Lee los modelos del entorno y escribe el reporte de la corrida en `llm_benchmark_latest.md`, dentro de `docs/evidence/`. El análisis comparativo de `docs/evidence/llm_comparison.md` se redacta a partir de esos reportes y el script no lo modifica. Cargue un solo modelo local a la vez.

```bash
# Workers AI
BENCH_REMOTE_BASE_URL=<LLM_BASE_URL> BENCH_REMOTE_API_KEY=<LLM_API_KEY> \
BENCH_REMOTE_MODELS=@cf/mistralai/mistral-small-3.1-24b-instruct \
  node scripts/run_python.cjs -m agent.bench.compare_models

# Ollama
BENCH_LOCAL_BASE_URL=http://localhost:11434/v1 BENCH_LOCAL_MODELS=qwen2.5:7b-instruct \
  node scripts/run_python.cjs -m agent.bench.compare_models

# LM Studio
BENCH_JSON_MODE=off BENCH_REASONING_EFFORT=false \
BENCH_LOCAL_BASE_URL=http://127.0.0.1:1234/v1 BENCH_LOCAL_MODELS=google/gemma-4-e2b \
  node scripts/run_python.cjs -m agent.bench.compare_models
```

`BENCH_JSON_MODE` y `BENCH_REASONING_EFFORT` funcionan igual que `LLM_JSON_MODE` y `LLM_REASONING_EFFORT`. `--output <ruta>` escribe el reporte en otro archivo.

**Matriz de cinco casos** (`analyze`, `question`, `missing_info`, `out_of_scope` y `tool_error`). Escribe `docs/evidence/agent_matrix.json`.

```bash
# En memoria: API, modelo .joblib y SQLite reales; modelo de lenguaje simulado
python scripts/run_agent_matrix.py --mode inprocess

# Contra los servicios y el modelo de lenguaje reales (requiere Docker Compose levantado)
python scripts/run_agent_matrix.py --mode live --agent-url http://localhost:8091 \
  --stop-predict-cmd "docker compose stop api" \
  --start-predict-cmd "docker compose start api"
```

## 9. Pruebas y verificaciones

```bash
pytest -m "not real_llm"                     # suite Python, sin llamadas a modelos de lenguaje
pytest -m "not real_llm" --cov=packages/pipeline --cov=apps/api --cov=apps/agent
pytest -m real_llm                           # pruebas manuales contra un modelo real (requiere .env)
pnpm --filter sms-sentinel-web test          # componentes de la web (Vitest)
pnpm build                                   # compilación de la web (tsc + vite)
python scripts/check_docs.py                 # puertos, rutas citadas y variables en la documentación
python scripts/verify_contributions.py       # trazabilidad de CONTRIBUCIONES.md
docker compose config -q                     # sintaxis de Docker Compose
pnpm lint                                    # Ruff (Python) y ESLint (web)
pnpm format:check                            # Ruff format (Python) y Prettier (web), sin modificar
pnpm format                                  # aplica el formato y las correcciones automáticas
pnpm exec playwright install chromium        # instala Chromium para Playwright (una sola vez)
pnpm test:e2e                                # suite E2E (requiere Docker levantado; usa E2E_BASE_URL, E2E_API_URL, E2E_AGENT_URL)
pnpm exam                                    # examen del modelo y del agente (subconjunto exam)
pnpm exam:demo                               # examen sobre los casos reservados para demo
```

`tests/test_inference_latency.py` mide tiempo real; en equipos lentos use `LATENCY_SLACK=2`.

Las specs E2E del agente (`e2e/06-agent.spec.ts` y `e2e/08-exam-demo.spec.ts`) verifican rutas elegidas por un LLM real, que no es determinista: tienen 2 reintentos y Playwright marca como `flaky` la prueba que solo pasa al reintentar. El resto de la suite no reintenta.

El examen imprime un resumen en consola y no escribe archivos. Para guardar el reporte en JSON y Markdown agregue `--output-dir <carpeta>` (por ejemplo `pnpm exam --output-dir <carpeta>`).

Códigos de salida de `pnpm exam` y `pnpm exam:demo`:

| Código | Significado |
|---|---|
| `0` | Corrida completa y umbrales de `ml/data/exam/thresholds.json` cumplidos (`exam:demo` no aplica umbrales). |
| `1` | Corrida completa, pero alguna métrica queda bajo su umbral. |
| `2` | Corrida incompleta: alguna solicitud falló (API o agente caídos, HTTP distinto de 200, o el agente devolvió `error: "llm_unavailable"`). Aplica también a `exam:demo`. |

## 10. Otros

- **Presentaciones:** `pnpm slides:generate` regenera la del Proyecto 1 y `pnpm slides:agent` la de la defensa del agente, cada una en versión clara y oscura (`docs/*_light.pptx` y `docs/*_dark.pptx`).
- **Reconfiguración en vivo:** cambie las stopwords (`packages/pipeline/nlp/stopwords_es.py`), los n-gramas (`packages/pipeline/nlp/pipeline_builder.py`) o los umbrales de riesgo (`apps/api/services/inference.py`), reentrene con `pnpm ml:train:fast` y compruebe con `pytest tests/test_live_reconfiguration.py -v`. El procedimiento y su motivación están en el [informe técnico](docs/informe_tecnico.md#6-protocolo-de-ensayos-y-reconfiguración-en-vivo).
