# Matriz de Trazabilidad de Criterios de Aceptación

Registro de criterios de aceptación por Historia de Usuario (`HU-NN`) y su prueba automatizada correspondiente (`tests/ruta.py::prueba`).
Cada historia de usuario posterior debe agregar sus filas en su propio Pull Request.

<!-- closed-hus: HU-09, HU-10, HU-11, HU-12, HU-13, HU-14, HU-15, HU-16, HU-18, HU-19, HU-20, HU-21, HU-22, HU-25, HU-26, HU-27, HU-28, HU-29 -->

| HU-NN | CA-n | Criterio | Prueba |
| :--- | :--- | :--- | :--- |
| HU-09 | CA-1 | Estructura de monorepo con directorios `apps/`, `packages/` y `ml/` | `tests/test_repo_layout.py::test_expected_directories_exist` |
| HU-09 | CA-2 | Directorios heredados `packages/web` y `packages/api` removidos | `tests/test_repo_layout.py::test_legacy_directories_do_not_exist` |
| HU-09 | CA-3 | `pnpm-workspace.yaml` apunta a `apps/*` | `tests/test_repo_layout.py::test_pnpm_workspace_points_to_apps` |
| HU-10 | CA-1 | `pyproject.toml` configura el paquete instalable `pipeline` | `tests/test_packaging.py::test_pyproject_configures_pipeline_package` |
| HU-10 | CA-2 | `requirements.txt` referencia el paquete instalable en modo editable (`-e .`) | `tests/test_packaging.py::test_requirements_references_editable_package` |
| HU-10 | CA-3 | Los módulos propios no manipulan `sys.path` | `tests/test_packaging.py::test_no_sys_path_in_owned_modules` |
| HU-11 | CA-1 | `apps/api/main.py` delegado en routers manteniendo contrato de `/health` | `tests/test_api_contract_snapshot.py::test_main_module_is_thin_and_has_no_sys_path_hack` |
| HU-11 | CA-2 | Servicio de inferencia calcula riesgo (`BAJO`, `MEDIO`, `CRÍTICO`) con umbrales exactos | `tests/test_inference_service.py::test_compute_risk_level_boundaries` |
| HU-11 | CA-3 | Snapshot `docs/contracts/api.openapi.json` coincide con `app.openapi()` | `tests/test_api_contract_snapshot.py::test_openapi_matches_frozen_snapshot` |
| HU-12 | CA-1 | Esquema estándar de 9 columnas validado por `validate_schema` | `tests/test_data_schema.py::test_validate_schema_accepts_valid_dataframe` |
| HU-12 | CA-2 | Limpieza decodifica entidades HTML y mapea marcadores IMC25 | `tests/test_data_cleaning.py::test_clean_text_maps_imc25_markers` |
| HU-12 | CA-3 | Deduplicación exacta y cuasi-duplicada con `group_key` determinista | `tests/test_data_dedup.py::test_deduplicate_dataframe_end_to_end` |
| HU-12 | CA-4 | `prepare_data.py` descubre adaptadores y particiona 80/20 sin fuga de grupos | `tests/test_prepare_data_integration.py::test_prepare_splits_end_to_end_in_temp_dir` |
| HU-13 | CA-1 | `_URL_REGEX` no enmascara palabras separadas por punto como `hoy.mañana` | `tests/test_nlp_preprocessing.py::test_url_masking_ignores_words_with_dots` |
| HU-13 | CA-2 | `_NUM_REGEX` colapsa números con múltiples separadores en un solo `TOKEN_NUM` | `tests/test_nlp_preprocessing.py::test_number_masking_collapses_formatted_numbers` |
| HU-13 | CA-3 | Política de emojis descarta símbolos Unicode de forma segura | `tests/test_nlp_preprocessing.py::test_emoji_policy_strips_emojis_safely` |
| HU-14 | CA-1 | Manifiesto `ml/data/sources.json` declara fuentes, licencias y hashes | `tests/test_sources_manifest.py::test_sources_manifest_entries_exist_and_declare_license` |
| HU-14 | CA-2 | Generador boliviano/LATAM determinista (`random_state=42`) con ambas clases | `tests/test_synthetic_generator.py::test_synthetic_generator_is_deterministic_with_seed_42` |
| HU-14 | CA-3 | Adaptadores cumplen contrato de 9 columnas y no solapan con conjuntos de desafío | `tests/test_sources_integration.py::test_sources_have_no_overlap_with_challenge_sets` |
| HU-15 | CA-1 | Conjuntos `challenge_dev` y `challenge_final` cumplen esquema y están disjuntos | `tests/test_challenge_set.py::test_challenge_ids_and_group_keys_disjoint` |
| HU-15 | CA-2 | Conjuntos de desafío no solapan con `train` ni `test` e incluyen los 9 ejemplos web | `tests/test_challenge_set.py::test_challenge_has_no_overlap_with_train_or_test` |
| HU-15 | CA-3 | `evaluate_challenge.py` reporta métricas por conjunto contra `.joblib` activo | `tests/test_evaluate_challenge.py::test_evaluate_challenge_returns_metrics_for_both_splits` |
| HU-16 | CA-1 | `train.py` ejecuta validación cruzada real sin métricas fijas y reporta media y desviación | `tests/test_metrics_schema.py::test_metrics_json_schema_has_real_cv_mean_and_std` |
| HU-16 | CA-2 | `train.py` soporta `--class-weight` y `--threshold` registrando `training_config` | `tests/test_train_options.py::test_train_and_evaluate_records_class_weight_and_threshold_in_metrics_json` |
| HU-16 | CA-3 | Reentrenamiento con `random_state=42` es determinista y reproducible | `tests/test_pipeline_reproducibility.py::test_training_reproducibility_with_fixed_seed` |
| HU-17 | CA-3 | Documentación e ejemplos de referencia consistentes y sin rutas rotas | `tests/test_frontend_assets.py::test_example_resources_and_no_hardcoded_samples` |
| HU-18 | CA-1 | Servicio `apps/agent` expone `GET /health` reportando modelo y estado de `/predict` | `tests/agent/test_agent_health.py::test_agent_health_reports_model_and_predict_up` |
| HU-18 | CA-2 | `POST /agent/chat` valida límites (`MAX_MESSAGE_CHARS`, `MAX_HISTORY_TURNS`) con HTTP 422 | `tests/agent/test_agent_chat_validation.py::test_agent_chat_returns_422_on_message_over_limit` |
| HU-18 | CA-3 | `OpenAILLMClient` reintenta una vez ante JSON inválido y no filtra claves en errores | `tests/agent/test_agent_llm_client.py::test_llm_client_retries_once_on_invalid_json_in_json_mode` |
| HU-19 | CA-1 | `classify_message` consume `POST /predict` con timeout de 5 s y construye `Verdict` | `tests/agent/test_agent_tools.py::test_classify_message_success_builds_exact_verdict` |
| HU-19 | CA-2 | `ClassifyToolRunner` aplica lista blanca, subcadena literal y tope `MAX_TOOL_CALLS` | `tests/agent/test_agent_tools.py::test_runner_allows_literal_substring_and_enforces_max_two_calls` |
| HU-19 | CA-3 | Veredicto del tool coincide campo a campo con `POST /predict` usando `.joblib` real | `tests/agent/test_agent_tools_integration.py::test_classify_tool_matches_predict_endpoint_field_by_field` |
| HU-20 | CA-1 | `IntentRouter` clasifica intención en JSON estricto y degrada a `fallback` tras reintento | `tests/agent/test_agent_router.py::test_router_returns_fallback_after_two_invalid_json_responses` |
| HU-20 | CA-2 | Ruta `analyze` delimita SMS en `<sms_data>` y resiste *prompt injection* | `tests/agent/test_agent_chat_integration.py::test_prompt_injection_in_sms_preserves_classifier_verdict` |
| HU-20 | CA-3 | Fallo o timeout de herramienta devuelve `tool_error` fijo sin segunda llamada LLM | `tests/agent/test_agent_chat_integration.py::test_tool_timeout_returns_tool_error_without_second_llm_call` |
| HU-21 | CA-1 | `DbRunRecorder` persiste fila en `agent_runs` y emite log JSON correlacionado por `run_id` | `tests/agent/test_agent_runs_integration.py::test_integration_record_creates_db_row_and_json_log_with_same_run_id` |
| HU-21 | CA-2 | Logs y registros recortan textos a `MAX_MESSAGE_CHARS` y redactan claves | `tests/agent/test_agent_runs.py::test_secrets_and_api_keys_are_redacted` |
| HU-21 | CA-3 | Caída de base de datos degrada con gracia sin lanzar excepción | `tests/agent/test_agent_runs_integration.py::test_integration_db_down_does_not_raise_and_logs_persistence_error` |
| HU-22 | CA-1 | Componentes del asistente conversacional y recursos existen en `apps/web` | `tests/test_frontend_assets.py::test_agent_chat_components_and_resources_exist` |
| HU-23 | CA-1 | Integración de las cinco rutas del agente (`analyze`, `question`, `missing_info`, `out_of_scope`, `tool_error`) | `tests/agent/test_agent_chat_integration.py::test_analyze_route_calls_tool_and_returns_classifier_verdict` |
| HU-24 | CA-1 | Configuración de modelo LLM por variables de entorno sin exposición de credenciales | `tests/agent/test_agent_llm_client.py::test_config_defaults_and_secret_safety` |
| HU-25 | CA-1 | `check_traceability.py` falla si una fila apunta a una prueba inexistente | `tests/test_check_scripts.py::test_check_traceability_fails_when_test_is_missing` |
| HU-25 | CA-2 | `check_traceability.py` falla ante filas duplicadas | `tests/test_check_scripts.py::test_check_traceability_fails_on_duplicate_rows` |
| HU-25 | CA-3 | `check_docs.py` falla ante puertos distintos entre `docker-compose.yml` y `README.md` | `tests/test_check_scripts.py::test_check_docs_fails_on_port_mismatch_between_compose_and_readme` |
| HU-25 | CA-4 | `check_docs.py` falla indicando archivo y línea ante ruta inexistente en docs | `tests/test_check_scripts.py::test_check_docs_fails_on_nonexistent_backticked_path_with_file_and_line` |
| HU-25 | CA-5 | `check_docs.py` falla si una variable de `config.py` falta en `.env.example` | `tests/test_check_scripts.py::test_check_docs_fails_when_config_env_var_missing_in_env_example` |
| HU-26 | CA-1 | `scripts/contract_map.py` tiene todos los endpoints en `implemented` verificados | `tests/test_contracts.py::test_implemented_rows_exist_everywhere` |
| HU-26 | CA-2 | Consistencia documental y trazabilidad válidas en el repositorio | `tests/test_check_scripts.py::test_check_docs_passes_on_valid_repo` |
| HU-27 | CA-1 | Esquemas Pydantic y tipos TypeScript coinciden en campos y rutas del agente | `tests/test_contracts.py::test_agent_route_values_match` |
| HU-27 | CA-2 | Snapshots OpenAPI en `docs/contracts/` coinciden con `app.openapi()` | `tests/test_contracts.py::test_snapshots_match_live_openapi` |
| HU-27 | CA-3 | Límites y variables de entorno sincronizados entre código, Compose, `.env.example` y README | `tests/test_contracts.py::test_limits_match_web_and_design` |
| HU-28 | CA-1 | Tokens de diseño cumplen contraste WCAG 2.1 AA y reglas de movimiento (`<= 150 ms`) | `tests/test_design_tokens.py::test_contrast_matches_documented_values` |
| HU-28 | CA-2 | Ausencia de degradados y `@keyframes` decorativos en componentes web | `tests/test_design_tokens.py::test_no_gradients_in_web_src` |
| HU-29 | CA-1 | Vistas migradas sin componentes heredados `Button.tsx`, `Card.tsx` ni `Badge.tsx` | `tests/test_frontend_assets.py::test_no_legacy_base_ui_components_or_imports` |
| HU-30 | CA-1 | Opciones de entrenamiento (`class_weight`, `threshold`) y evaluación de desafío operativas | `tests/test_evaluate_challenge.py::test_evaluate_challenge_cli_json_and_split_filter` |
| HU-17 | CA-1 | Las cifras del informe técnico y de la presentación coinciden con `ml/models/metrics.json` | `tests/test_docs_consistency.py::test_informe_metrics_match_metrics_json` |
| HU-17 | CA-2 | El informe técnico describe deduplicación y no afirma ausencia de duplicados en crudo | `tests/test_docs_consistency.py::test_informe_does_not_claim_no_duplicates` |
