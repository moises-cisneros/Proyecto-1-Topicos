# Comparación de Modelos LLM para el Agente (HU-24)

- **Fecha de ejecución:** 2026-12-06 08:14:01 UTC
- **Conjunto fijo de evaluación:** 20 solicitudes (`analyze`, `question`, `missing_info`, `out_of_scope`)
- **Criterio de selección por defecto:** Mayor tasa de ruta correcta; desempate por menor latencia p95.
- **Comando reproducible:** `node scripts/run_python.cjs -m agent.bench.compare_models`

## Resultados por Modelo

| Proveedor | Modelo | Estado | Ruta correcta | JSON válido 1.ª | Latencia p50 (ms) | Latencia p95 (ms) | Observaciones |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| Workers AI | `@cf/mistralai/mistral-small-3.1-24b-instruct` | no medido | - | - | - | - | Credenciales de Workers AI no configuradas (WORKERS_AI_BASE_URL/CLOUDFLARE_ACCOUNT_ID y token) |
| Workers AI | `@cf/meta/llama-3.3-70b-instruct-fp8-fast` | no medido | - | - | - | - | Credenciales de Workers AI no configuradas (WORKERS_AI_BASE_URL/CLOUDFLARE_ACCOUNT_ID y token) |
| Ollama | `llama3.2:3b` | no medido | - | - | - | - | Servidor Ollama no disponible en http://localhost:11434 (ConnectError) |
| Ollama | `qwen3:4b` | no medido | - | - | - | - | Servidor Ollama no disponible en http://localhost:11434 (ConnectError) |

## Selección de Modelo por Defecto

- **Resultado:** Ningún modelo estuvo disponible durante esta ejecución; todos quedaron marcados como `no medido` con su motivo explícito sin inventar cifras.
- **Valor configurado en `.env.example`:** `LLM_MODEL=llama3.2:3b` (respaldo local configurado en `apps/agent/config.py`; para Workers AI el respaldo es `@cf/mistralai/mistral-small-3.1-24b-instruct`).
