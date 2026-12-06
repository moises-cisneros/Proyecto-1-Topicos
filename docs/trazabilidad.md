# Matriz de Trazabilidad de Criterios de Aceptación

Registro de criterios de aceptación por Historia de Usuario (`HU-NN`) y su prueba automatizada correspondiente (`tests/ruta.py::prueba`).
Cada historia de usuario posterior debe agregar sus filas en su propio Pull Request.

<!-- closed-hus: HU-09 -->

| HU-NN | CA-n | Criterio | Prueba |
| :--- | :--- | :--- | :--- |
| HU-09 | CA-1 | Estructura de monorepo con directorios `apps/`, `packages/` y `ml/` | `tests/test_repo_layout.py::test_expected_directories_exist` |
| HU-09 | CA-2 | Directorios heredados `packages/web` y `packages/api` removidos | `tests/test_repo_layout.py::test_legacy_directories_do_not_exist` |
| HU-09 | CA-3 | `pnpm-workspace.yaml` apunta a `apps/*` | `tests/test_repo_layout.py::test_pnpm_workspace_points_to_apps` |
| HU-25 | CA-1 | `check_traceability.py` falla si una fila apunta a una prueba inexistente | `tests/test_check_scripts.py::test_check_traceability_fails_when_test_is_missing` |
| HU-25 | CA-2 | `check_traceability.py` falla ante filas duplicadas | `tests/test_check_scripts.py::test_check_traceability_fails_on_duplicate_rows` |
| HU-25 | CA-3 | `check_docs.py` falla ante puertos distintos entre `docker-compose.yml` y `README.md` | `tests/test_check_scripts.py::test_check_docs_fails_on_port_mismatch_between_compose_and_readme` |
| HU-25 | CA-4 | `check_docs.py` falla indicando archivo y línea ante ruta inexistente en docs | `tests/test_check_scripts.py::test_check_docs_fails_on_nonexistent_backticked_path_with_file_and_line` |
| HU-25 | CA-5 | `check_docs.py` falla si una variable de `config.py` falta en `.env.example` | `tests/test_check_scripts.py::test_check_docs_fails_when_config_env_var_missing_in_env_example` |
| HU-17 | CA-1 | Las cifras del informe técnico y de la presentación coinciden con `ml/models/metrics.json` | `tests/test_docs_consistency.py::test_informe_metrics_match_metrics_json` |
| HU-17 | CA-2 | El informe técnico describe deduplicación y no afirma ausencia de duplicados en crudo | `tests/test_docs_consistency.py::test_informe_does_not_claim_no_duplicates` |
