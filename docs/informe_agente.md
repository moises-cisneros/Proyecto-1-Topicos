# Informe del Agente Conversacional: SMS Sentinel

> **Proyecto:** SMS Sentinel — Detección de Spam y Phishing en SMS mediante NLP y Machine Learning  
> **Versión Base:** `08f510b` (`chore: actualizar rutas de Dockerfile y docker-compose`)  
> **Rama de Entrega:** `docs/hu26-delivery-docs` (Issue `#33` / HU-26)  
> **Servicio:** `apps/agent/` (FastAPI en puerto `8091`)  
> **Documentos Relacionados:** [ARCHITECTURE.md](../ARCHITECTURE.md) · [Informe Técnico](informe_tecnico.md) · [Guion de Defensa](guion_defensa.md)

---

## 1. Alcance y Versión Base

A partir de la versión base **`08f510b`**, el sistema evolucionó desde un clasificador SMS con API REST (`8090`), frontend React (`3090`) y auditoría PostgreSQL (`5439`) hacia una arquitectura extendida con un **servicio de agente conversacional independiente** (`apps/agent/`, puerto `8091`) conectado al modelo de clasificación (`POST /predict`), a un cliente LLM compatible con la API de OpenAI (Workers AI / Ollama) y a su propia tabla de auditoría (`agent_runs`).

La entrega final se consolida en la rama **`docs/hu26-delivery-docs`**, integrando contratos verificables entre servicios, trazabilidad de criterios de aceptación (`docs/trazabilidad.md`) y la documentación técnica y de defensa.

---

## 2. Diagrama de Flujo del Agente

El siguiente diagrama describe el flujo de ejecución de `RouterAgentService` (`apps/agent/service.py`) ante una solicitud `POST /agent/chat`:

```mermaid
flowchart TD
    U["Cliente Web / API (POST /agent/chat :8091)"] --> V{"Validación Pydantic\nMAX_MESSAGE_CHARS=1000\nMAX_HISTORY_TURNS=6"}
    V -->|Inválido| E422["HTTP 422 Unprocessable Entity"]
    V -->|Válido| R["IntentRouter (LLMClient json_mode=True, T=0)"]
    R -->|JSON inválido 1er intento| R2["Reintento único de Router"]
    R2 -->|JSON inválido persistente| FB["Ruta: fallback\n(respuesta fija sin tool)"]
    R -->|OK| D{"Despacho por ruta"}

    D -->|question| Q["Especialista de preguntas\n(LLM sin herramientas)"]
    D -->|missing_info| MI["Respuesta acotada: solicitar SMS"]
    D -->|out_of_scope| OOS["Respuesta acotada: fuera de alcance"]
    D -->|analyze| EX{"¿Texto SMS extraído\nno vacío?"}

    EX -->|Vacío| MI
    EX -->|No vacío| TR["ClassifyToolRunner\n(ALLOWED_TOOLS, subcadena literal, max 2)"]
    TR -->|"POST /predict (:8090)\nTOOL_TIMEOUT_S=5s"| API["API Clasificador (.joblib)"]

    API -->|Timeout / Error HTTP| TE["Ruta: tool_error\n(respuesta fija, verdict=null, sin 2ª llamada LLM)"]
    API -->|Verdict inmutable| SP["Especialista de análisis (Prompt Chaining)\nSMS delimitado en <sms_data>...</sms_data>"]

    FB --> REC["DbRunRecorder (agent_runs) + Log JSON (run_id)"]
    Q --> REC
    MI --> REC
    OOS --> REC
    TE --> REC
    SP --> REC
    REC --> RES["AgentChatResponse (reply, route, tool_calls, verdict, run_id)"]
```

---

## 3. Justificación de Patrones de Diseño

### 3.1 Router + Especialistas (`apps/agent/router.py`, `apps/agent/prompts/`)

- **Por qué se eligió:** Separar la clasificación de intención (`IntentRouter`) de la generación de respuesta final evita un *prompt* monolítico con instrucciones contradictorias, reduce el consumo de tokens por turno y permite resolver rutas de control (`missing_info`, `out_of_scope`, `fallback`) sin invocar herramientas ni realizar una segunda llamada al LLM.
- **Alternativa descartada:** Un único *prompt* *zero-shot* con instrucciones de formato libre y decisión implícita de herramienta, que incrementa la tasa de alucinación de rutas y dificulta las pruebas deterministas.

### 3.2 Tool Use (`apps/agent/tools/classify.py`, `apps/agent/tools/registry.py`)

- **Por qué se eligió:** El LLM **nunca** clasifica un SMS por intuición ni calcula probabilidades; delega la clasificación en el pipeline determinista (`POST /predict`, TF-IDF + Regresión Logística) mediante `classify_message`. `ClassifyToolRunner` aplica tres guardas de seguridad:
  1. **Lista blanca estricta:** `ALLOWED_TOOLS = {"classify_message"}`.
  2. **Validación de subcadena literal:** `message_to_analyze` debe aparecer literalmente en el mensaje del usuario, impidiendo que el LLM reescriba o manipule el texto evaluado.
  3. **Tope y timeout:** máximo `MAX_TOOL_CALLS = 2` por solicitud y `TOOL_TIMEOUT_S = 5` segundos.
- **Invariante:** El objeto `Verdict` se construye directamente desde la respuesta JSON de `/predict` y el especialista no puede alterarlo.

### 3.3 Prompt Chaining (`apps/agent/chain.py`, `apps/agent/service.py`)

- **Por qué se eligió:** En la ruta `analyze`, la salida estructurada del `IntentRouter` alimenta la invocación de `classify_message`, y el veredicto devuelto alimenta al especialista de análisis. Para mitigar ataques de *prompt injection* incrustados en el SMS, el texto del usuario se encapsula en `<sms_data>...</sms_data>` escapando cualquier etiqueta de cierre interna antes de enviarlo al especialista.
- **Trazabilidad:** Cada ejecución queda registrada en `agent_runs` (`DbRunRecorder` con degradación elegante si la BD falla) y en logs JSON estructurados correlacionados por `run_id`.

---

## 4. Matriz de Pruebas y Evidencia

Las pruebas unitarias y de integración sin red (`pytest -m "not real_llm"`) validan cada ruta de forma determinista en `tests/agent/`. La corrida reproducible contra los servicios reales y la comparativa de modelos corresponden a las historias paralelas **HU-23** y **HU-24**, cuyas rutas de evidencia planificadas se referencian a continuación:

| Caso | Escenario | Ruta esperada | Verificación automatizada (sin red) | Evidencia planificada (HU-23) |
| :---: | :--- | :--- | :--- | :--- |
| **1** | Solicitud válida con SMS sospechoso o legítimo | `analyze` (invoca `classify_message`, `verdict` coincide con `/predict`) | `tests/agent/test_agent_chat_integration.py::test_analyze_route_calls_tool_and_returns_classifier_verdict` | [`docs/evidence/agent_matrix.json`](evidence/agent_matrix.json) (caso 1) |
| **2** | Consulta conceptual sobre smishing / funcionamiento del sistema | `question` (sin llamadas a herramientas) | `tests/agent/test_agent_chat_integration.py::test_question_route_makes_no_tool_calls` | [`docs/evidence/agent_matrix.json`](evidence/agent_matrix.json) (caso 2) |
| **3** | Solicitud incompleta (pide analizar sin incluir el SMS) | `missing_info` (pide el texto, sin herramienta) | `tests/agent/test_agent_chat_integration.py::test_missing_info_route_asks_for_message_without_tool_call` | [`docs/evidence/agent_matrix.json`](evidence/agent_matrix.json) (caso 3) |
| **4** | Solicitud fuera de alcance (tema ajeno a SMS / ciberseguridad) | `out_of_scope` (rechazo acotado, sin herramienta) | `tests/agent/test_agent_chat_integration.py::test_out_of_scope_route_refuses_without_tool_call` | [`docs/evidence/agent_matrix.json`](evidence/agent_matrix.json) (caso 4) |
| **5** | Fallo o caída del servicio de predicción (`POST /predict`) | `tool_error` (respuesta fija, `verdict=null`, sin 2ª llamada LLM, error en `agent_runs`) | `tests/agent/test_agent_chat_integration.py::test_tool_timeout_returns_tool_error_without_second_llm_call` | [`docs/evidence/agent_matrix.json`](evidence/agent_matrix.json) (caso 5) |

### Comparativa de Modelos LLM (HU-24)

La evaluación comparativa entre **Cloudflare Workers AI** (Mistral Small 3.1 y Llama 3.3 70B) y modelos locales de **Ollama** (`llama3.2:3b` y `qwen3:4b`) sobre un conjunto fijo de 20 casos (tasa de ruta correcta, JSON válido al primer intento y latencia p50/p95) se documenta en la evidencia planificada de HU-24: [`docs/evidence/llm_comparison.md`](evidence/llm_comparison.md) (generada mediante `apps/agent/bench/compare_models.py`).

---

## 5. Declaración de Uso de IA

* **Herramientas utilizadas:** Se emplearon asistentes basados en modelos de lenguaje (LLMs) como soporte de *pair-programming* para generar esqueletos iniciales de módulos, pruebas unitarias y de integración (`pytest` y `Vitest`), y para asistir en la redacción y estructuración de la documentación técnica.
* **Verificaciones realizadas manualmente y por ejecución directa:**
  1. Revisión de la arquitectura de puertos y adaptadores (`apps/agent/ports.py`) y del contrato único (`scripts/contract_map.py`, `docs/contracts/agent.openapi.json`).
  2. Inspección de los límites de seguridad y guardas del agente (`MAX_MESSAGE_CHARS`, `MAX_HISTORY_TURNS`, `MAX_TOOL_CALLS`, lista blanca `ALLOWED_TOOLS`, validación de subcadena literal y delimitación `<sms_data>`).
  3. Ejecución local de las suites y scripts de control:
     - `pytest -m "not real_llm"` (incluyendo `tests/test_contracts.py` y `tests/agent/`)
     - `pnpm --filter sms-sentinel-web test` y `pnpm build`
     - `python scripts/verify_contributions.py`
     - `python scripts/check_docs.py`
     - `python scripts/check_traceability.py`
  4. Revisión manual del historial Git para confirmar autoría humana exclusiva (`moises-cisneros`) y ausencia de atribuciones artificiales.

---

## 6. Limitaciones Conocidas

1. **Dependencia de proveedor LLM externo:** Aunque el servicio `apps/agent` abstrae el proveedor vía `OpenAILLMClient`, su latencia y disponibilidad dependen de Workers AI u Ollama (`LLM_TIMEOUT_S = 20`). Ante respuestas JSON inválidas tras un reintento, el agente degrada de forma segura a `fallback`.
2. **Dependencia del servicio de predicción (`8090`):** Si `POST /predict` no responde dentro de `TOOL_TIMEOUT_S = 5` s, la ruta `analyze` responde `tool_error` sin emitir veredicto para evitar clasificaciones inventadas por el LLM.
3. **Acotamiento de entrada e historial:** El agente limita los mensajes a `1000` caracteres y el historial a `6` turnos (`MAX_HISTORY_TURNS = 6`), adecuado para análisis puntual de SMS pero no para auditorías de documentos extensos.
4. **Cobertura lingüística:** Tanto el clasificador como los *prompts* de especialistas están optimizados para SMS en español (incluyendo variantes LATAM/bolivianas) y no cubren otros idiomas.
