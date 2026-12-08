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
* **Nueva variable de entorno:** agregarla a `scripts/contract_map.py` (`ENV_VARS`), `.env.example`, `docker-compose.yml`, la lista de variables del `README.md` y la tabla de `QUICKSTART.md` (sección 3).

## 5. Formato y Estilo de Código

El formato no se discute en las revisiones: lo deciden las herramientas.

| Lenguaje | Formateador | Linter | Configuración |
| :--- | :--- | :--- | :--- |
| Python | Ruff format | Ruff | `pyproject.toml` (`[tool.ruff]`) |
| TypeScript / React | Prettier | ESLint | `apps/web/.prettierrc.json` y `apps/web/eslint.config.js` |

* Antes de cada commit, ejecuta `pnpm format` (formatea y aplica las correcciones automáticas) y luego `pnpm lint`.
* El CI falla si `pnpm lint` o `pnpm format:check` encuentran problemas.
* Si una regla no aplica a un caso concreto, desactívala solo en esa línea y explica el motivo en un comentario.

## 6. Verificaciones Antes de un Pull Request

Antes de abrir un Pull Request, ejecuta las mismas verificaciones que corre el CI (no requieren claves de LLM). La lista de comandos está en [QUICKSTART.md, sección 9](QUICKSTART.md#9-pruebas-y-verificaciones).

Para validar el sistema completo con el stack de Docker levantado (`pnpm docker:up`):

* **Pruebas E2E (Playwright):** instala Chromium una vez con `pnpm exec playwright install chromium` y ejecuta `pnpm test:e2e` (configurable mediante `E2E_BASE_URL`, `E2E_API_URL` y `E2E_AGENT_URL`).
* **Examen del modelo y del agente:** ejecuta `pnpm exam` (subconjunto `exam`) y `pnpm exam:demo` (casos reservados para presentación).

El registro de commits y decisiones se lleva en [CONTRIBUCIONES.md](CONTRIBUCIONES.md), no en esta guía.
