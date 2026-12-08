# Informe del Agente Conversacional: SMS Sentinel

> **Proyecto:** SMS Sentinel, detección de spam y phishing en SMS mediante NLP y Machine Learning
> **Versión base del Proyecto 1:** `08f510b` (`chore: actualizar rutas de Dockerfile y docker-compose`, 2026-11-05). El tag `entrega-final` (`cd83383`, 2026-11-02) marca la entrega del Proyecto 1; `08f510b` desciende de él y solo añade la optimización del pipeline (`af0e80a`) y las rutas de Docker. El agente se construyó sobre `08f510b`.
> **Servicio del agente:** `apps/agent/` (FastAPI, puerto `8091`)
> **Documentos relacionados:** [ARCHITECTURE.md](../ARCHITECTURE.md) · [QUICKSTART.md](../QUICKSTART.md) · [README](../README.md) · [Informe técnico del clasificador](informe_tecnico.md)

---

## 1. Caso de uso

- **Tarea:** el usuario pega un SMS sospechoso (o hace una pregunta sobre smishing) y el agente responde si el mensaje es spam o phishing, con una recomendación.
- **Entrada:** `message` (hasta 1.000 caracteres) e `history` (hasta 6 turnos).
- **Resultado verificable:** `reply`, `route`, `verdict` (etiqueta, probabilidad y riesgo, tomados de `POST /predict`), `tool_calls` y `run_id`. El veredicto lo construye el código con la respuesta real del clasificador del primer parcial; el modelo de lenguaje solo redacta la explicación.
- **Integración:** la web del Proyecto 1 incluye la pestaña del agente (`apps/web/src/components/agent/AgentChat.tsx`), que llama a `POST /agent/chat`.

Respecto de la versión base, se añadieron `apps/agent/` (servicio independiente que consume `/predict` por HTTP), la tabla `agent_runs` y la configuración 100 % por entorno. El detalle de la arquitectura está en [ARCHITECTURE.md](../ARCHITECTURE.md).

---

## 2. Diagrama de flujo

Flujo de `RouterAgentService` (`apps/agent/service.py`) ante `POST /agent/chat`:

```mermaid
flowchart TD
    U["Cliente Web / API (POST /agent/chat :8091)"] --> V{"Validación Pydantic\nMAX_MESSAGE_CHARS=1000\nMAX_HISTORY_TURNS=6"}
    V -->|Inválido| E422["HTTP 422 Unprocessable Entity"]
    V -->|Válido| R["IntentRouter (LLMClient json_mode=True, T=0)"]
    R -->|JSON inválido 1er intento| R2["Reintento único de Router"]
    R2 -->|JSON inválido persistente| FB["Ruta: fallback\n(respuesta fija sin tool)"]
    R -->|Fallo proveedor LLM| FB
    R -->|OK| D{"Despacho por ruta"}

    D -->|question| Q["Especialista de preguntas\n(LLM sin herramientas)"]
    Q -->|Fallo proveedor LLM| FB
    D -->|missing_info| MI["Respuesta acotada: solicitar SMS"]
    D -->|out_of_scope| OOS["Respuesta acotada: fuera de alcance"]
    D -->|analyze| EX{"¿Texto SMS extraído\nno vacío?"}

    EX -->|Vacío| MI
    EX -->|No vacío| TR["ClassifyToolRunner\n(ALLOWED_TOOLS, subcadena literal, max 2)"]
    TR -->|"POST /predict (:8090)\nTOOL_TIMEOUT_S=5s"| API["API Clasificador (.joblib)"]

    API -->|Timeout / Error HTTP| TE["Ruta: tool_error\n(respuesta fija, verdict=null, sin 2ª llamada LLM)"]
    API -->|Verdict inmutable| SP["Especialista de análisis (Prompt Chaining)\nSMS delimitado en <sms_data>...</sms_data>"]
    SP -->|Fallo proveedor LLM| SPD["Respuesta determinista desde Verdict\n(ruta analyze, error llm_unavailable)"]

    FB --> REC["DbRunRecorder (agent_runs) + Log JSON (run_id)"]
    Q --> REC
    MI --> REC
    OOS --> REC
    TE --> REC
    SP --> REC
    SPD --> REC
    REC --> RES["AgentChatResponse (reply, route, tool_calls, verdict, run_id)"]
```

---

## 3. Patrones de diseño y dónde intervienen

| Patrón | Dónde interviene | Código |
| :--- | :--- | :--- |
| **Router y especialistas** | Una primera llamada al modelo clasifica la intención (`analyze`, `question`, `missing_info`, `out_of_scope`) y el código despacha a un flujo especializado. Las rutas de control no invocan herramientas ni una segunda llamada. | `apps/agent/router.py`, `apps/agent/prompts/` |
| **Tool use** | En `analyze` el agente llama a `classify_message` (`POST /predict`). Lista cerrada (`ALLOWED_TOOLS = {"classify_message"}`), `message_to_analyze` debe ser un fragmento literal de la entrada, máximo 2 llamadas y 5 s por herramienta. | `apps/agent/tools/classify.py`, `apps/agent/tools/registry.py` |
| **Prompt chaining** | El texto extraído por el router alimenta la herramienta y el resultado de la herramienta alimenta una segunda llamada que redacta la recomendación. El SMS se entrega delimitado en `<sms_data>...</sms_data>` y se escapan etiquetas de cierre internas. | `apps/agent/chain.py`, `apps/agent/service.py`, `apps/agent/prompts/analyze.py` |

**Por qué estos tres:** el clasificador del primer parcial es determinista y ya existe, por lo que el modelo de lenguaje no debe inventar veredictos (tool use). Separar la intención de la redacción evita un único prompt con instrucciones contradictorias y permite resolver sin herramienta las solicitudes incompletas o ajenas (router). Encadenar el resultado verificable con la redacción mantiene el veredicto fuera del control del modelo (chaining). Human in the loop queda como mejora opcional.

**Límites** (`apps/agent/limits.py`): entrada de 1 a 1.000 caracteres, 6 turnos de historial, 2 llamadas a herramientas, 5 s por herramienta y 20 s por llamada al modelo, temperatura 0. Si el JSON del router es inválido tras un reintento, la ruta es `fallback` con respuesta fija (`error="invalid_router_json"`). Ante fallos del proveedor LLM (`LLMClientError` por timeouts o errores HTTP como `429`), el router y el especialista `question` degradan a `fallback` con respuesta fija (`error="llm_unavailable"`), mientras que `analyze` conserva el `verdict` y `tool_calls` de `classify_message` y construye una respuesta determinista en español (`error="llm_unavailable"`).

**Registro:** cada ejecución se guarda en la tabla `agent_runs` (opcional, con `AGENT_DATABASE_URL`; sin ella el agente responde y solo emite el log) y en una línea JSON por ejecución (`sms_sentinel.agent`), correlacionadas por `run_id`.

---

## 4. Modelos de lenguaje

El cliente (`apps/agent/llm_client.py`) habla con cualquier servidor que exponga `/chat/completions` compatible con OpenAI. Endpoint, modelo y clave salen solo del entorno (`LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`, `LLM_JSON_MODE`, `LLM_REASONING_EFFORT`); el código no define valores por defecto.

| Proveedor | Modelo medido | Evidencia |
| :--- | :--- | :--- |
| **Cloudflare Workers AI** (remoto) | `@cf/mistralai/mistral-small-3.1-24b-instruct`, configurado hoy en `LLM_MODEL` | [`docs/evidence/llm_comparison.md`](evidence/llm_comparison.md) |
| **Ollama** (local) | `qwen2.5:7b-instruct` | Mismo archivo |
| **LM Studio** (local) | `google/gemma-4-e2b`. Requiere `LLM_JSON_MODE=off` y `LLM_REASONING_EFFORT=false` | Mismo archivo |

`LLM_JSON_MODE=off` es necesario con LM Studio porque rechaza `response_format.type = json_object` (comprobado con una petición directa: `'response_format.type' must be 'json_schema' or 'text'`).

### 4.1 Benchmark sobre 20 solicitudes fijas (2026-12-07)

Un modelo cargado a la vez: se cargó, se midió y se descargó antes del siguiente. Límite de 20 s por llamada (`LLM_TIMEOUT_S`).

| Proveedor | Modelo | Ruta correcta | JSON válido al 1.er intento | Latencia p50 | Latencia p95 | Con el prompt original |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| Workers AI | `@cf/mistralai/mistral-small-3.1-24b-instruct` | **100 %** | **100 %** | **1.177 ms** | **1.904 ms** | 80 % |
| Ollama | `qwen2.5:7b-instruct` | 95 % | 95 % | 4.525 ms | 13.183 ms | 85 % |
| LM Studio | `google/gemma-4-e2b` | 25 % | 25 % | 20.328 ms | 20.373 ms | 30 % |

**Por qué fallaban y qué se corrigió.** Con el prompt original todas las respuestas incorrectas eran JSON válido, pero con la ruta equivocada:

- **Mistral** pedía el mensaje (`missing_info`) cuando el SMS parecía inofensivo ("Hola mamá, salgo de la universidad…") o venía después de una pregunta.
- **Qwen** respondía `question` a temas ajenos ("¿Cuál es la capital de Francia?").

El prompt del router (`apps/agent/prompts/router.py`) ahora tiene:

- reglas en orden de prioridad, que aclaran que todo texto que sigue al pedido es el SMS aunque parezca legítimo y que `question` se limita a temas de smishing, spam o SMS Sentinel;
- cinco ejemplos que no coinciden con ningún caso del benchmark.

Con 12 mensajes de validación aparte, Workers AI pasó de 11/12 a 12/12 y Ollama de 10/12 a 12/12.

**Selección:** Workers AI para la demostración (100 % y la menor latencia); Ollama con `qwen2.5:7b-instruct` como alternativa sin red. `google/gemma-4-e2b` no fallaba por el prompt sino por el razonamiento: casi todas las solicitudes agotaban los 20 s. Con el razonamiento desactivado (`LLM_REASONING_EFFORT=false`, que el agente envía como `reasoning_effort: "none"`, el único valor que lo logró en LM Studio) acierta el 100 % de los casos con p50 de 0,98 s y 12/12 en la validación aparte. El detalle está en [`docs/evidence/llm_comparison.md`](evidence/llm_comparison.md).

---

## 5. Matriz de pruebas y evidencia

Cinco casos generados con `python scripts/run_agent_matrix.py --mode live` y guardados en [`docs/evidence/agent_matrix.json`](evidence/agent_matrix.json) (2026-12-07, modo `live`: servicios de Docker Compose, modelo `.joblib` real, **modelo de lenguaje real** `@cf/mistralai/mistral-small-3.1-24b-instruct` en Workers AI y auditoría en PostgreSQL). Resultado: 5 de 5 casos pasan, y las cinco ejecuciones quedaron registradas en la tabla `agent_runs`. El modo `inprocess` (modelo de lenguaje simulado) sigue disponible para una corrida determinista sin red.

| Caso | Escenario | Entrada | Ruta esperada | Ruta observada | Prueba automatizada (`tests/agent/test_agent_chat_integration.py`) | Registro (`run_id` en `agent_runs`) |
| :---: | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | Solicitud válida con el modelo del primer parcial | SMS de cuenta bancaria bloqueada con URL y teléfono | `analyze`, `classify_message` ejecutada | `analyze`, riesgo CRÍTICO, 5,7 s | `test_analyze_route_calls_tool_and_returns_classifier_verdict` | `132e9113-70bd-4164-8639-6bfa5a39e813` |
| 2 | Otra ruta: pregunta conceptual | Pregunta sobre qué es el smishing | `question`, sin herramientas | `question` | `test_question_route_makes_no_tool_calls` | `0019d2dd-6cf6-46c7-b2aa-116dd2d7fce9` |
| 3 | Solicitud incompleta | Pide revisar un mensaje sin incluirlo | `missing_info` | `missing_info` | `test_missing_info_route_asks_for_message_without_tool_call` | `b0efef8a-dbe8-4da4-8573-82370179d56b` |
| 4 | Fuera de alcance | Pregunta por la capital de Francia | `out_of_scope` | `out_of_scope` | `test_out_of_scope_route_refuses_without_tool_call` | `c3882829-1505-4695-bf3b-0fcf0d15efbf` |
| 5 | Fallo del servicio de predicción | SMS válido con `/predict` detenido | `tool_error`, `verdict=null`, sin 2.ª llamada al modelo | `tool_error` | `test_tool_timeout_returns_tool_error_without_second_llm_call` | `b99d800c-5419-47c4-830b-e6492d358182` |

En el caso 5 el script detiene el contenedor `api`, el agente responde `tool_error` sin una segunda llamada al modelo de lenguaje y luego el script vuelve a levantar `api`. Los comandos para reproducir la matriz están en [QUICKSTART.md, sección 8](../QUICKSTART.md#8-agente-benchmark-y-matriz). Dentro de Docker, `docker-compose.yml` fija `PREDICT_BASE_URL` y `AGENT_DATABASE_URL` con las direcciones de la red de Compose, así que los valores locales de `.env` no lo afectan.

**Suite automatizada:** en la corrida completa (`pytest -m "not real_llm"`) se validaron las pruebas unitarias, de integración y de contratos del agente y del pipeline (incluidas `LLM_REASONING_EFFORT`, cliente HTTP, credenciales de base de datos y esquema del conjunto de examen).

---

## 5.1 Pruebas E2E (Playwright)

La suite en `e2e/` (`playwright.config.ts`) verifica de extremo a extremo la integración del agente en la web real (`web :3090`, `api :8090`, `agent :8091`, `postgres :5439`) con **22/22 pruebas en verde**:

- `e2e/06-agent.spec.ts`: comprueba los 4 chips de ejemplo, el enrutamiento real de `analyze`, `question`, `missing_info` y `out_of_scope`, la tarjeta de veredicto con la traza de `classify_message` y el seguimiento multi-turno.
- `e2e/07-contracts.spec.ts`: verifica `GET /health` de API y agente y los rechazos HTTP 422 en `POST /agent/chat` (mensaje vacío o superior al límite).
- `e2e/08-exam-demo.spec.ts`: envía a través del chat web los 6 casos `demo` de `ml/data/exam/exam_agent.json` y valida ruta y etiqueta frente al LLM real.
- **Defectos de UI/API corregidos durante la verificación E2E:** auto-selección del modelo ganador en `MetricsDashboard` (carrera con `localStorage`), duplicación de `role="alert"` al subir CSV inválido y ordenación de `/history` por `id` descendente.

---

## 5.2 Examen del agente

El conjunto independiente `ml/data/exam/exam_agent.json` reúne **28 casos** (22 `exam` y 6 `demo`) que cubren `analyze` (13), `question` (6), `missing_info` (5), `out_of_scope` (4) y conversaciones multi-turno. Los resultados de la corrida completa (`--subset all`) son:

- **Exactitud de ruta (`route_accuracy`):** `100.00%` (`1.0`, 28/28; umbral mínimo `0.90` en `ml/data/exam/thresholds.json`).
- **Exactitud de etiqueta en `analyze` (`label_accuracy`):** `92.31%` (`0.9231`, 12/13).
- **Desglose por ruta:** `analyze` 12/13 (`0.9231`), `question` 6/6 (`1.0`), `missing_info` 5/5 (`1.0`), `out_of_scope` 4/4 (`1.0`).
- **Latencia del agente:** `p50 = 3.52 s` (`3523.70 ms`), `p95 = 9.83 s` (`9833.57 ms`).
- **Modelo de lenguaje de la corrida oficial:** `google/gemma-4-e2b` en LM Studio (local, sin razonamiento), registrado en `agent_model` del reporte. La corrida se hizo con la alternativa local porque la cuota diaria gratuita de Workers AI (10.000 *neurons*, compartida por todos sus modelos) se agotó con las pruebas E2E; la corrida previa con `@cf/mistralai/mistral-small-3.1-24b-instruct` obtuvo la misma exactitud de ruta (28/28) y de etiqueta (12/13), con el mismo único fallo. Ante un fallo del proveedor (por ejemplo HTTP 429) el agente no devuelve un error HTTP: si ya tenía el veredicto de `classify_message`, `analyze` lo conserva con una respuesta determinista; en el router y en `question` responde por la ruta `fallback`. En ambos casos marca `error="llm_unavailable"`.
- **Fallo observado (1):** el caso `ag_ex_04` (*"Hola! Cambie de numero, porfa pasame el codigo de 6 digitos de WhatsApp que te llego por error"*) fue enrutado correctamente a `analyze` y delegó en `classify_message`, pero el clasificador devolvió `ham` en lugar de `spam`. Este resultado refleja el límite conocido del modelo frente a ingeniería social de robo de códigos 2FA sin URL ni léxico bancario explícito.

---

## 6. Declaración de uso de IA

- **Herramientas:** se usaron asistentes basados en modelos de lenguaje como apoyo de *pair-programming* para esqueletos de módulos, pruebas unitarias y de integración (`pytest`, `Vitest`) y redacción de documentación técnica.
- **Verificación humana y por ejecución:**
  1. Revisión de la arquitectura de puertos y adaptadores (`apps/agent/ports.py`) y de los límites y guardas del agente.
  2. Ejecución de la suite (`pytest -m "not real_llm"`), `python scripts/check_docs.py` y el benchmark y la matriz descritos arriba.
- **Cifras de este informe:** las de las secciones 4.1 y 5 provienen de los archivos de evidencia citados, generados en ejecuciones del 2026-12-06 y 2026-12-07.

---

## 7. Limitaciones conocidas

1. **Modelos con razonamiento:** sin `LLM_REASONING_EFFORT=false`, `google/gemma-4-e2b` razona y supera casi siempre el límite fijo de 20 s (`LLM_TIMEOUT_S`). El parámetro no se probó con otros modelos con razonamiento.
2. **Benchmark limitado al router:** las 20 solicitudes miden la elección de ruta y el formato JSON, no la calidad de la recomendación redactada en la segunda llamada. Las latencias locales dependen del equipo del autor.
3. **Dependencia del servicio de predicción:** si `POST /predict` no responde en 5 s, la ruta `analyze` devuelve `tool_error` sin veredicto, para no inventar clasificaciones.
4. **Entrada acotada:** 1.000 caracteres y 6 turnos; adecuado para SMS, no para documentos extensos.
5. **Idioma:** el clasificador y los prompts están pensados para SMS en español.
6. **Disponibilidad del proveedor LLM:** si el proveedor externo devuelve errores HTTP (como `429` por cuota) o agota el timeout, el agente no devuelve HTTP 500: degrada a `fallback` en enrutamiento/`question`, o entrega el veredicto del clasificador con una recomendación determinista en `analyze` (`error="llm_unavailable"`).
