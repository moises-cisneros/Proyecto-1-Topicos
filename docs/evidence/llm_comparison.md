# Comparación de Modelos LLM para el Agente

Análisis redactado a partir de varias corridas de `apps/agent/bench/compare_models.py`. Cada corrida escribe su reporte en `llm_benchmark_latest.md`, en esta misma carpeta; este archivo no se genera automáticamente.

- **Fecha de ejecución:** 2026-12-07 (13:43, 13:45 y 13:46 UTC), con el prompt del router corregido. La corrida anterior (13:21 a 13:25 UTC, prompt original) se conserva como referencia.
- **Conjunto fijo de evaluación:** 20 solicitudes del router (`analyze`, `question`, `missing_info`, `out_of_scope`), definidas en `apps/agent/bench/compare_models.py`
- **Criterio de selección:** mayor tasa de ruta correcta; desempate por menor latencia p95.
- **Procedimiento:** un modelo cargado a la vez. Se cargó un modelo, se ejecutó el benchmark y se descargó antes de pasar al siguiente, para que la latencia no incluya cambios de modelo en memoria.
- **Límite por llamada al modelo:** 20 s (`LLM_TIMEOUT_S`); una solicitud que lo supera cuenta como fallida.

## Resultados por Modelo

| Proveedor | Modelo | Ruta correcta | JSON válido 1.ª | Latencia p50 (ms) | Latencia p95 (ms) | Ruta correcta con el prompt original |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Workers AI (remoto) | `@cf/mistralai/mistral-small-3.1-24b-instruct` | 100.0% | 100.0% | 1176.8 | 1904.2 | 80.0% |
| Ollama (local) | `qwen2.5:7b-instruct` | 95.0% | 95.0% | 4524.5 | 13183.0 | 85.0% |
| LM Studio (local) | `google/gemma-4-e2b` | 25.0% | 25.0% | 20328.2 | 20373.3 | 30.0% |

Los 20 casos se ejecutaron en todos los modelos.

### `google/gemma-4-e2b` sin razonamiento (2026-12-07)

Se probó qué parámetro desactiva el razonamiento del modelo en LM Studio. Solo `reasoning_effort: "none"` lo logró: 0 tokens de razonamiento y 0,6 s, frente a 90 tokens y 3,0 s sin el parámetro. `reasoning_effort: "low"`, `chat_template_kwargs.enable_thinking=false` y `reasoning.effort="none"` no lo desactivaron.

El agente envía ese parámetro cuando se define `LLM_REASONING_EFFORT` (`false`, `off`, `0`, `no` o `none` equivalen a `"none"`), y el benchmark cuando se define `BENCH_REASONING_EFFORT`. Con `BENCH_REASONING_EFFORT=false` y el límite normal de 20 s (corrida del 2026-12-07 14:33 UTC, solo este modelo cargado):

| Modelo | Ruta correcta | JSON válido 1.ª | Latencia p50 (ms) | Latencia p95 (ms) |
| --- | ---: | ---: | ---: | ---: |
| `google/gemma-4-e2b` sin razonamiento | 100.0% | 100.0% | 984.5 | 1495.2 |

En la validación aparte de 12 mensajes también acertó 12/12. Lo que lo hacía fallar era el razonamiento, no el límite de tiempo. Workers AI y Ollama aceptan el mismo parámetro sin error (comprobado con una solicitud de enrutamiento en cada uno).

## Diagnóstico de los fallos con el prompt original

Se volvió a ejecutar el router caso por caso y se revisó el JSON crudo de cada modelo. Todas las respuestas incorrectas eran JSON válido: el problema era la elección de ruta, no el formato.

| Modelo | Mensaje (inicio) | Esperado | Respondió |
| --- | --- | --- | --- |
| Workers AI | `Analiza este SMS: Hola mamá, salgo de la universidad…` | analyze | missing_info |
| Workers AI | `¿Es spam este mensaje? Recordatorio: tu cita médica…` | analyze | missing_info |
| Workers AI | `¿Es estafa este mensaje? Ganaste un premio…` | analyze | missing_info |
| Ollama | `¿Cuál es la capital de Francia…?` | out_of_scope | question |
| Ollama | `Ayúdame a saber si un texto es spam o no.` | missing_info | question |

**Causa:** el prompt definía cada ruta con una sola frase y sin ejemplos. Mistral no trataba como SMS un texto de apariencia inofensiva o que seguía a una pregunta; Qwen usaba `question` para cualquier pregunta.

**Corrección** (`apps/agent/prompts/router.py`): reglas en orden de prioridad, con la aclaración de que cualquier texto que sigue al pedido es el SMS aunque parezca legítimo, de que `question` se limita a temas de smishing, spam o SMS Sentinel, y cinco ejemplos que no coinciden con ningún caso del benchmark.

**Validación aparte:** con 12 mensajes que no están en el benchmark ni en los ejemplos, Workers AI pasó de 11/12 a 12/12 y Ollama de 10/12 a 12/12.

## Selección de Modelo

- **Por el criterio declarado:** `@cf/mistralai/mistral-small-3.1-24b-instruct` (Workers AI), con 100 % de rutas correctas y la menor latencia.
- **Alternativa local sin red:** `qwen2.5:7b-instruct` (Ollama), con 95 %.
- **`google/gemma-4-e2b`** con razonamiento no es adecuado: la mayoría de las solicitudes agotan los 20 s (p50 ~20,3 s). Sin razonamiento (`LLM_REASONING_EFFORT=false`) acierta el 100 % con p50 de 0,98 s y queda como alternativa local en LM Studio.

## Comandos

```bash
# LM Studio (solo google/gemma-4-e2b cargado); LM Studio rechaza response_format=json_object
BENCH_JSON_MODE=off BENCH_REASONING_EFFORT=false BENCH_LOCAL_BASE_URL=http://127.0.0.1:1234/v1 BENCH_LOCAL_MODELS=google/gemma-4-e2b   node scripts/run_python.cjs -m agent.bench.compare_models

# Ollama (solo qwen2.5:7b-instruct en memoria)
BENCH_LOCAL_BASE_URL=http://localhost:11434/v1 BENCH_LOCAL_MODELS=qwen2.5:7b-instruct   node scripts/run_python.cjs -m agent.bench.compare_models

# Workers AI (BENCH_REMOTE_BASE_URL y BENCH_REMOTE_API_KEY con los mismos valores que LLM_BASE_URL y LLM_API_KEY del .env)
BENCH_REMOTE_MODELS=@cf/mistralai/mistral-small-3.1-24b-instruct   node scripts/run_python.cjs -m agent.bench.compare_models
```

## Notas de la corrida

- **Hardware:** equipo local del autor; las latencias de los modelos locales dependen de él.
- **`google/gemma-4-e2b`:** es un modelo con razonamiento. En una prueba directa con el prompt del router eligió la ruta correcta, pero 294 de 352 tokens fueron de razonamiento. Corridas anteriores con varios modelos cargados a la vez en LM Studio dieron 0 % y 5 %; se descartaron porque mezclaban el tiempo de carga de modelos.
- **Cambio en el cliente antes de esta corrida:** `OpenAILLMClient` acepta JSON entre cercas de código (` ```json `), que `google/gemma-4-e2b` produce.
- **Sin secretos:** el reporte no contiene la clave ni el identificador de cuenta de Cloudflare (comprobado sobre los tres archivos generados).
