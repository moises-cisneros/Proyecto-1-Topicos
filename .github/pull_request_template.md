## 1. Resumen de la Funcionalidad / Cambio
<!-- Resumen conciso de qué se implementa o corrige en esta rama -->

* **Issue Vinculada:** Closes #
* **Rama de Origen:** `feat/` o `fix/`
* **Rama de Destino:** `main`

---

## 2. Decisiones Técnicas y Justificación para la Defensa
<!-- Esta sección documenta el racional que luego se registra en CONTRIBUCIONES.md -->

* **¿Por qué se hizo de esta forma?:**
* **Alternativa técnica evaluada y descartada:**

---

## 3. Checklist de Verificación y Calidad

* [ ] **Conventional Commits:** Todos los commits siguen el estándar `tipo(alcance): descripción`.
* [ ] **Trazabilidad:** Sin atribuciones de IA ni firmas artificiales en mensajes ni comentarios.
* [ ] **Contratos y nombres sincronizados:** `scripts/contract_map.py`, snapshots OpenAPI y tipos web al día.
* [ ] **Documentos actualizados:** `README.md`, `ARCHITECTURE.md`, `AGENTS.md`, `CONTRIBUTING.md` y `.env.example` consistentes.
* [ ] **Trazabilidad de criterios:** Filas agregadas en `docs/trazabilidad.md` (`python scripts/check_traceability.py` en verde).
* [ ] **Pruebas unitarias y de integración agregadas:** Suite pasando localmente (`pytest -m "not real_llm"` y `pnpm --filter sms-sentinel-web test`).
* [ ] **Determinismo:** Semillas aleatorias fijadas (`random_state=42`) en componentes estocásticos.
* [ ] **Registro en CONTRIBUCIONES.md:** Tabla de contribución actualizada con el hash y motivo.

---

## 4. Evidencia de Ejecución / Pruebas
<!-- Salida de terminal de pytest, curl o capturas de la UI/logs si aplica -->

```bash
# Ejemplo: pytest tests/
```
