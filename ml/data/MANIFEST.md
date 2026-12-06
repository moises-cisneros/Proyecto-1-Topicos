# Manifiesto de Datos (`ml/data/`)

Este directorio centraliza los conjuntos de datos de **SMS Sentinel**, sus particiones reproducibles y los conjuntos de desafío aislados.

## 1. Inventario de Conjuntos

| Archivo | Split (`data_schema.py`) | Propósito | Regla de Uso |
| :--- | :--- | :--- | :--- |
| `ml/data/raw/sms_spanish.csv` | — | Corpus crudo original en español (5572 registros crudos). | Solo lectura; fuente base para limpieza, deduplicación y partición. |
| `ml/data/raw/imc25/imc25_es.csv` | — | Muestra del corpus real de smishing en español IMC25 (licencia `CC BY 4.0`, `origin=real`, tope `1500` en `sources.json`). | Regenerar con `python -m ml.scripts.download_sources --source imc25`. |
| `ml/data/raw/tanaos/tanaos_es.csv` | — | Muestra sintética de SMS en español Tanaos (licencia `MIT`, `origin=synthetic`, tope `1000` en `sources.json`). | Regenerar con `python -m ml.scripts.download_sources --source tanaos`. |
| `ml/data/raw/synthetic_bo/synthetic_bo.csv` | — | Generador determinista propio de smishing y `ham` boliviano/LATAM (licencia `MIT`, `origin=synthetic`, `random_state=42`, tope `800` en `sources.json`). | Regenerar con `python -m ml.scripts.generate_synthetic --random-state 42`. |
| `ml/data/sources.json` | — | Registro declarativo de fuentes externas/sintéticas, licencias, rutas, topes (`max_rows`) y semilla. | Fuente de verdad para descubrimiento y mezcla con topes por fuente. |
| `ml/data/processed/train.csv` | `train` | Partición de entrenamiento (4080 filas: 3573 `ham`, 507 `spam`). | Entrenamiento y validación cruzada (5-Fold Stratified CV). |
| `ml/data/processed/test.csv` | `test` | Partición holdout de prueba (1021 filas: 894 `ham`, 127 `spam`). | Congelada para evaluación final; prohibido ajustar hiperparámetros sobre ella. |
| `ml/data/challenge/challenge_dev.csv` | `challenge_dev` | 24 mensajes escritos a mano, incluyendo los 9 ejemplos de la interfaz web. | Medir mejoras de smishing actual y falsos positivos difíciles durante decisiones de ajuste (HU-16). |
| `ml/data/challenge/challenge_final.csv` | `challenge_final` | 20 mensajes escritos a mano de smishing moderno y `ham` difícil. | Evaluación única al cierre de HU-16; no usar durante sintonización de umbrales ni mezcla. |

## 2. Fuentes Registradas y Conteos (5101 registros procesados)

| Fuente | Licencia | Tope | Filas Crudas | Filas Procesadas |
| :--- | :--- | :---: | :---: | :---: |
| `sms_spanish` | CC BY 4.0 / UCI ML Repository | Sin tope | 5572 | 5101 |

## 3. Contrato de Esquema (`ml/scripts/data_schema.py`)

Los conjuntos procesados y de desafío cumplen estrictamente el contrato estándar:

* **Columnas:** `id`, `text`, `label`, `category`, `source`, `origin`, `country`, `group_key`, `split`.
* **Etiquetas (`LABELS`):** `ham`, `spam`.
* **Origen (`ORIGINS`):** `real`, `synthetic`.
* **Splits (`SPLITS`):** `train`, `test`, `challenge_dev`, `challenge_final`.

## 4. Reglas de Aislamiento y Cero Fuga

1. No existen textos duplicados exactos ni cuasi-duplicados tras `data_dedup.py`, y ningún `group_key` se divide entre `train.csv` y `test.csv`.
2. Ningún texto de `challenge_dev.csv` ni `challenge_final.csv` puede aparecer en `train.csv` o `test.csv`.
3. `challenge_dev.csv` y `challenge_final.csv` son disjuntos tanto en texto normalizado como en `group_key` e `id`.
4. La integridad y separación se verifican automáticamente mediante `pytest tests/test_challenge_set.py` y `pytest tests/test_data_integrity.py`.
