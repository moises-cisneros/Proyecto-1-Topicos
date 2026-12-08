# SMS Sentinel

> **Detección de spam y smishing en SMS en español mediante NLP y Machine Learning, con un agente conversacional que usa el clasificador como herramienta.**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python Version](https://img.shields.io/badge/Python-3.12%2B-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688.svg)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/Frontend-React%20%2B%20TypeScript-61DAFB.svg)](https://reactjs.org/)
[![PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL-336791.svg)](https://www.postgresql.org/)

SMS Sentinel clasifica un SMS como legítimo (`ham`) o fraudulento (`spam`), indica su nivel de riesgo y explica paso a paso cómo procesó el texto. Está pensado para mensajes breves en español, con lenguaje coloquial, enlaces acortados, teléfonos y urgencia fabricada. Un agente conversacional permite pegar un SMS o preguntar sobre smishing en lenguaje natural; el veredicto siempre lo da el clasificador, no el modelo de lenguaje.

---

## Camino rápido

```bash
git clone https://github.com/moises-cisneros/Proyecto-Topicos && cd Proyecto-Topicos
pnpm setup:env      # crea .env y .venv e instala las dependencias de Python
# Edite .env: para el agente, defina LLM_BASE_URL, LLM_MODEL y LLM_API_KEY (ver QUICKSTART.md, sección 3)
pnpm docker:up      # levanta base de datos, API, agente y web
```

Después abra la web en <http://localhost:3090>. La instalación local sin Docker, el entrenamiento, la evaluación y las pruebas están en **[QUICKSTART.md](QUICKSTART.md)**.

---

## Arquitectura

```mermaid
flowchart LR
    U(["Usuario"]) --> WEB["Web<br/>React + TypeScript<br/>:3090"]
    WEB -->|"REST /predict, /nlp/debug,<br/>/metrics, /history"| API["API de clasificación<br/>FastAPI<br/>:8090"]
    WEB -->|"POST /agent/chat"| AGENT["Servicio agente<br/>FastAPI<br/>:8091"]
    AGENT -->|"herramienta classify_message<br/>POST /predict"| API
    AGENT -->|"/chat/completions"| LLM["Modelo de lenguaje<br/>Workers AI, Ollama o LM Studio"]
    API --> PIPE["Pipeline único sklearn<br/>NLP + TF-IDF + Regresión Logística<br/>spam_detector_pipeline.joblib"]
    API -->|"message_audits"| DB[("PostgreSQL<br/>:5439")]
    AGENT -->|"agent_runs"| DB
```

| Componente | Ubicación | Resumen |
| :--- | :--- | :--- |
| Web | `apps/web/` | Analizador individual y por lotes CSV, visor del procesamiento NLP, métricas, historial y chat con el agente |
| API de clasificación | `apps/api/` | Carga el pipeline en memoria y responde `/predict` con etiqueta, probabilidad y riesgo. Si la base de datos falla, sigue clasificando |
| Pipeline NLP y ML | `packages/pipeline/` | Normalización con tokens (`TOKEN_URL`, `TOKEN_TEL`, `TOKEN_NUM`), stopwords con lista blanca, stemming, n-gramas y TF-IDF, todo dentro de un único `Pipeline` serializado |
| Agente | `apps/agent/` | Router y especialistas, tool use y prompt chaining. Límites de entrada y de llamadas, y registro de cada ejecución |
| Datos y modelos | `ml/` | Fuentes, particiones, conjuntos de desafío, scripts de preparación y artefactos entrenados |

Detalle de capas, contratos entre servicios, esquema de base de datos y puertos: **[ARCHITECTURE.md](ARCHITECTURE.md)**.

---

## Resultados

**Clasificador** (conjunto de prueba de 1.067 mensajes; cifras de `ml/models/metrics.json`):

| Modelo | Exactitud | F1 macro | Precisión spam | Recall spam | Falsos positivos |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Regresión Logística (en producción) | 98,41 % | 0,9668 | 95,24 % | 93,33 % | 0,76 % |

**Agente** (enrutamiento correcto en 20 solicitudes fijas; `docs/evidence/llm_comparison.md`):

| Proveedor | Modelo | Ruta correcta |
| :--- | :--- | ---: |
| Workers AI | `@cf/mistralai/mistral-small-3.1-24b-instruct` | 100 % |
| LM Studio | `google/gemma-4-e2b` (sin razonamiento) | 100 % |
| Ollama | `qwen2.5:7b-instruct` | 95 % |

La comparación con DummyClassifier y Naive Bayes, el análisis de errores y la evaluación en conjuntos de desafío están en el [informe técnico](docs/informe_tecnico.md). El diseño del agente, su matriz de pruebas y el diagnóstico de los modelos de lenguaje están en el [informe del agente](docs/informe_agente.md).

---

## Documentación

| Documento | Contenido |
| :--- | :--- |
| [QUICKSTART.md](QUICKSTART.md) | Instalación, variables de entorno, servicios, datos, entrenamiento, evaluación, uso, benchmark del agente y pruebas |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Organización del monorepo, contratos entre servicios, flujo del agente, puertos y modelo de datos |
| [docs/informe_tecnico.md](docs/informe_tecnico.md) | Problema, dataset y EDA, pipeline NLP, modelos, métricas, errores y reconfiguración en vivo |
| [docs/informe_agente.md](docs/informe_agente.md) | Caso de uso del agente, diagrama, patrones, modelos de lenguaje, matriz de pruebas y limitaciones |
| [ml/data/MANIFEST.md](ml/data/MANIFEST.md) | Inventario de datos, fuentes, licencias y reglas contra fugas |
| [docs/evidence/](docs/evidence/) | Evidencias reproducibles: matriz del agente y comparación de LLMs |
| [docs/contracts/](docs/contracts/) | Contratos OpenAPI de la API y del agente |
| `docs/presentacion_sms_sentinel_light.pptx`, `docs/presentacion_sms_sentinel_dark.pptx` | Presentación del Proyecto 1 (10 diapositivas con notas del orador), generada con `pnpm slides:generate` |
| `docs/presentacion_agente_light.pptx`, `docs/presentacion_agente_dark.pptx` | Presentación de la defensa del agente (4 diapositivas con notas del orador), generada con `pnpm slides:agent` |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Guía para desarrolladores: commits, ramas, contratos, formato y verificaciones |
| [AGENTS.md](AGENTS.md) | La misma guía para agentes de IA que trabajan en el repositorio |
| [CONTRIBUCIONES.md](CONTRIBUCIONES.md) | Registro de commits y de las decisiones de cada contribución |

---

## Puertos y variables de entorno

| Servicio | Puerto |
| :--- | :---: |
| Web | `3090` |
| API de clasificación | `8090` |
| Agente | `8091` |
| PostgreSQL | `5439` |

Variables (descripción completa en [QUICKSTART.md, sección 3](QUICKSTART.md#3-configuración-env)): `DATABASE_URL`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`, `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`, `LLM_JSON_MODE`, `LLM_REASONING_EFFORT`, `PREDICT_BASE_URL`, `AGENT_DATABASE_URL`, `VITE_AGENT_BASE_URL`, `API_PROXY_TARGET` y `LATENCY_SLACK`.

---

## Estructura del repositorio

```
apps/
  api/        API de clasificación (FastAPI): routers, servicios de inferencia y persistencia
  agent/      Servicio agente (FastAPI): router, cadena, herramientas, prompts, registro y benchmark
  web/        Web (React + Vite + TypeScript)
packages/
  pipeline/   Paquete NLP y ML: nlp/ (normalización, stopwords, tokenización, pipeline) y models/ (train, evaluate)
ml/
  data/       raw/, processed/, challenge/, exam/, sources.json y MANIFEST.md
  models/     spam_detector_pipeline.joblib y metrics.json
  notebooks/  01_eda.ipynb y 02_nlp_experiments.ipynb
  scripts/    descarga de fuentes, limpieza, deduplicación, sintéticos, partición y evaluación de desafío
resources/    ejemplos (samples.json, batch_samples.csv) y mockups
scripts/      ejecución de Python y API, verificaciones de docs y contribuciones, contratos y presentación
tests/        suite pytest (incluye tests/agent/)
e2e/          suite E2E con Playwright sobre el stack desplegado
docs/         informes, evidencias, contratos y presentación
```

---

## Calidad y autoría

- Commits con [Conventional Commits](https://www.conventionalcommits.org/), firmados por el autor (`moises-cisneros`). Reglas en [CONTRIBUTING.md](CONTRIBUTING.md) y trazabilidad en [CONTRIBUCIONES.md](CONTRIBUCIONES.md).
- Reproducibilidad: `random_state=42` y partición estratificada 80/20 fija.
- Formato y lint: Ruff para Python; Prettier y ESLint para la web (`pnpm format`, `pnpm lint`).
- Verificaciones automáticas: suite pytest, pruebas de la web, compilación, consistencia de documentación, pruebas E2E (`pnpm exec playwright install chromium` + `pnpm test:e2e` con Docker levantado, configurables con `E2E_BASE_URL`, `E2E_API_URL` y `E2E_AGENT_URL`) y examen del modelo/agente (`pnpm exam`, `pnpm exam:demo`). Detalle completo en [QUICKSTART.md, sección 9](QUICKSTART.md#9-pruebas-y-verificaciones).
- **Uso de asistentes de IA:** se usaron modelos de lenguaje como apoyo para generar esqueletos de código, pruebas y redacción. El autor dirigió la arquitectura y validó todo el resultado. La declaración detallada está en cada informe.

## Licencia

MIT. Ver [LICENSE](LICENSE).
