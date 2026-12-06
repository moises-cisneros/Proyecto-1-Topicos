# Manifiesto de Datos (`ml/data/`)

Este directorio centraliza los conjuntos de datos de **SMS Sentinel**, sus particiones reproducibles y los conjuntos de desafío aislados.

## 1. Inventario de Conjuntos

| Archivo | Split (`data_schema.py`) | Propósito | Regla de Uso |
| :--- | :--- | :--- | :--- |
| `ml/data/raw/sms_spanish.csv` | — | Corpus crudo original en español (5804 registros crudos). | Solo lectura; fuente base para limpieza, deduplicación y partición. |
| `ml/data/processed/train.csv` | `train` | Partición de entrenamiento (4266 filas: 3665 `ham`, 601 `spam`). | Entrenamiento y validación cruzada (5-Fold Stratified CV). |
| `ml/data/processed/test.csv` | `test` | Partición holdout de prueba (1067 filas: 917 `ham`, 150 `spam`). | Congelada para evaluación final; prohibido ajustar hiperparámetros sobre ella. |
| `ml/data/challenge/challenge_dev.csv` | `challenge_dev` | 24 mensajes escritos a mano, incluyendo los 9 ejemplos de la interfaz web. | Medir mejoras de smishing actual y falsos positivos difíciles durante decisiones de ajuste (HU-16). |
| `ml/data/challenge/challenge_final.csv` | `challenge_final` | 20 mensajes escritos a mano de smishing moderno y `ham` difícil. | Evaluación única al cierre de HU-16; no usar durante sintonización de umbrales ni mezcla. |

## 2. Fuentes Registradas y Conteos (5333 registros procesados)

| Fuente | Licencia | Tope | Filas Crudas | Filas Procesadas |
| :--- | :--- | :---: | :---: | :---: |
| `imc25` | CC BY 4.0 | 1500 | 16 | 16 |
| `sms_spanish` | CC BY 4.0 / UCI ML Repository | Sin tope | 5572 | 5101 |
| `synthetic_bo` | MIT | 800 | 200 | 200 |
| `tanaos` | MIT | 1000 | 16 | 16 |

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
