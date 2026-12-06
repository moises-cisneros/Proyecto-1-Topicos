# Guía de Contribución y Buenas Prácticas de Git (CONTRIBUTING.md)

Este documento define el flujo de trabajo y las normas de control de versiones requeridas para el desarrollo del proyecto **SMS Sentinel**.

## 1. Reglas Fundamentales del Repositorio

* **Autoría Individual:** Todo commit debe reflejar el nombre y correo del autor registrado en Git.
* **Prohibición de Atribuciones IA:** No utilizar etiquetas `Co-authored-by` asociadas a asistentes artificiales.
* **Historial Limpio:** No realizar *force push* (`git push --force`) ni reescritura destructiva de la rama principal (`squash` masivo) para mantener un historial de cambios granular, auditable y trazable.

## 2. Formato de Mensajes de Commit (Conventional Commits)

Se exige el uso estricto del estándar Conventional Commits:

```text
<tipo>(<alcance opcional>): <descripción concisa en imperativo y minúsculas>

[cuerpo opcional detallando el porqué y las alternativas consideradas]
```

### Tipos Permitidos

* `feat`: Nueva funcionalidad (ej. `feat(nlp): implementar normalizador con tokens semanticos`).
* `fix`: Corrección de un fallo (ej. `fix(api): validar texto vacio en endpoint predict`).
* `docs`: Cambios exclusivamente en documentación (ej. `docs: actualizar informe con matriz de confusion`).
* `test`: Adición o refactorización de pruebas (ej. `test(pipeline): anadir pruebas unitarias de tokenizacion`).
* `refactor`: Cambio de código que no añade features ni corrige bugs (ej. `refactor(models): modularizar gridsearch`).
* `chore`: Mantenimiento, dependencias o configuración Docker (ej. `chore(docker): mapear puerto postgres a 5439`).

## 3. Estrategia de Ramas

* `main`: Rama de producción estable. Contiene las versiones estables y liberaciones del sistema.
* `feat/<nombre-funcionalidad>`: Rama para el desarrollo de módulos (ej. `feat/hu01-data-eda`, `feat/hu02-nlp-pipeline`).
* Se integra a `main` mediante Pull Request tras verificar las pruebas automatizadas del pipeline de CI.

## 4. Contratos Compartidos (API, Agente y Web)

La fuente única de nombres es `scripts/contract_map.py` (una fila por endpoint). `tests/test_contracts.py` falla si un endpoint, función web, tipo, campo, límite o variable de entorno se llama distinto en otro lado.

* **Regenerar los snapshots OpenAPI** (`docs/contracts/`): `python scripts/export_contracts.py`. Confirmar el diff en el mismo PR; el CI ejecuta `pytest`, que falla si el snapshot no coincide con `app.openapi()`.
* **Pasar una fila de `declared` a `implemented`:** construir el endpoint y el handler, crear la función web, cambiar `status` en `scripts/contract_map.py`, regenerar los snapshots y ejecutar `pytest tests/test_contracts.py`.
* **Renombrar algo del contrato:** cambiar el nombre en `ARCHITECTURE.md`, en el código y en `scripts/contract_map.py` dentro del mismo PR.
* **Nueva variable de entorno:** agregarla a `scripts/contract_map.py` (`ENV_VARS`), `.env.example`, `docker-compose.yml` y la tabla del `README.md`.

## 5. Verificaciones Locales y Trazabilidad

Antes de abrir un Pull Request, ejecuta las mismas verificaciones que corre el pipeline de CI (no requieren claves de LLM):

```bash
# Pruebas Python con cobertura (excluyendo llamadas a LLM reales)
pytest -m "not real_llm" --cov=packages/pipeline --cov=apps/api --cov=apps/agent

# Pruebas y compilación del frontend web
pnpm --filter sms-sentinel-web test
pnpm --filter sms-sentinel-web build

# Consistencia de documentación, trazabilidad de CA y registro de contribuciones
python scripts/check_docs.py
python scripts/check_traceability.py
python scripts/verify_contributions.py

# Sintaxis de Docker Compose
docker compose config -q
```

* Cada historia de usuario debe agregar sus criterios de aceptación y pruebas en `docs/trazabilidad.md` (`HU-NN | CA-n | criterio | tests/ruta.py::prueba`). Actualmente cubre de `HU-09` a `HU-30` y todos los endpoints de `scripts/contract_map.py` figuran en estado `implemented`.
