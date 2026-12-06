# Guion de Defensa Oral (2 Minutos) — SMS Sentinel

> **Duración objetivo:** 2:00 minutos (~270 palabras)  
> **Rama de entrega:** `docs/hu26-delivery-docs` · **Versión base:** `08f510b`

---

## 0:00 – 0:25 | Problema y Evolución desde la Base (`08f510b`)

«**SMS Sentinel** detecta *smishing* y *spam* en SMS en español combinando un pipeline único de NLP con TF-IDF y Regresión Logística. A partir de la versión base `08f510b`, el sistema mantuvo el clasificador en el puerto `8090`, el frontend React en `3090` y PostgreSQL en `5439`, e incorporó un **servicio de agente conversacional independiente** en FastAPI (`apps/agent/`, puerto `8091`) para asistir al analista sin acoplar el modelo ML al proveedor de lenguaje.»

## 0:25 – 0:55 | Patrones de Diseño y Flujo del Agente

«El agente implementa tres patrones concretos en `RouterAgentService`:
1. **Router + Especialistas:** `IntentRouter` clasifica primero la intención en modo JSON estricto (`analyze`, `question`, `missing_info`, `out_of_scope`), con un único reintento y degradación a `fallback`.
2. **Tool Use:** En la ruta `analyze`, el LLM **no** clasifica por su cuenta; invoca la herramienta `classify_message` contra `POST /predict` con timeout de `5 s`, construyendo un `Verdict` inmutable.
3. **Prompt Chaining:** La salida de la herramienta alimenta al especialista de análisis para explicar el riesgo al usuario.»

## 0:55 – 1:25 | Guardas de Seguridad, Contratos y Trazabilidad

«Para evitar alucinaciones o *prompt injection*, `ClassifyToolRunner` impone lista blanca (`ALLOWED_TOOLS`), valida que `message_to_analyze` sea subcadena literal del mensaje y limita a `2` llamadas por turno. El SMS se encapsula en etiquetas `<sms_data>` escapadas, la entrada se acota a `1000` caracteres y `6` turnos, y cada ejecución se audita por `run_id` en la tabla `agent_runs` y logs JSON. Además, `scripts/contract_map.py` mantiene sincronizados OpenAPI, Python y TypeScript sin rutas en estado `declared`.»

## 1:25 – 2:00 | Evidencia, Pruebas y Cierre

«La matriz de cinco casos —análisis válido, pregunta, información faltante, fuera de alcance y fallo del clasificador (`tool_error`)— está cubierta por pruebas automatizadas sin red en `tests/agent/` y enlazada a la evidencia de corrida real en `docs/evidence/agent_matrix.json`, junto con la comparativa Workers AI vs. Ollama en `docs/evidence/llm_comparison.md`. Toda la entrega está validada con `pytest`, `Vitest`, `check_docs.py`, `check_traceability.py` y `verify_contributions.py`.»
