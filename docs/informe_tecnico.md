# Informe Técnico: SMS Sentinel

## Detección de Spam y Phishing en SMS mediante NLP y Machine Learning

> **Sistema:** SMS Sentinel — Security Operations & Threat Gateway  
> **Autor:** Moises Cisneros (`moisescisnerosdl@gmail.com`)  
> **Fecha:** Noviembre 2026  
> **Licencia:** MIT  

---

## 1. Definición del Problema y Justificación del Dominio

El fraude mediante mensajería móvil corta (SMS), comúnmente denominado **Smishing** o **SMS Phishing**, constituye uno de los vectores primarios de ingeniería social y suplantación de identidad en el sector financiero y de telecomunicaciones. A diferencia de las comunicaciones tradicionales de correo electrónico (que cuentan con cabeceras SPF, DKIM y DMARC), el protocolo SMS carece de autenticación nativa del remitente a nivel de usuario final, permitiendo que actores maliciosos disfracen alertas de transferencias no autorizadas, bloqueos de cuenta o entrega de paquetes para sustraer credenciales bancarias.

El objetivo de **SMS Sentinel** es construir una solución completa de ciberseguridad que opere como pasarela de inspección previa a la entrega. El sistema ingesta mensajes en español, aplica un pipeline determinista de Procesamiento de Lenguaje Natural (NLP), ejecuta inferencia en memoria en menos de 2 milisegundos en el mejor caso (referencia de peor caso: aproximadamente 5 milisegundos, ver la sección de latencia de inferencia) mediante un clasificador supervisado de Machine Learning, persiste cada transacción de auditoría de forma inmutable en PostgreSQL y ofrece una interfaz web profesional con capacidad de análisis individual, ingesta masiva de archivos CSV y calibración de umbrales de decisión en vivo.

---

## 2. Dataset y Análisis Exploratorio de Datos (EDA)

### 2.1 Origen, Licencia y Protocolo de Preparación

* **Repositorio Fuente:** [`dbarbedillo/SMS_Spam_Multilingual_Collection_Dataset`](https://huggingface.co/datasets/dbarbedillo/SMS_Spam_Multilingual_Collection_Dataset) alojado en Hugging Face.
* **Origen Académico:** Derivado y traducido al español a partir del corpus canónico de referencia internacional *SMS Spam Collection Dataset*, compilado originalmente por Tiago A. Almeida y José María Gómez Hidalgo en el [UCI Machine Learning Repository](https://archive.ics.uci.edu/dataset/228/sms+spam+collection) (2012).
* **Licencia:** Abierta para investigación académica y desarrollo tecnológico (CC BY 4.0 / Public Domain).
* **Fuentes Complementarias en Español y Contexto Boliviano (`ml/data/sources.json`):**
  * **IMC25 (`ml/scripts/sources/imc25.py`, `origin=real`, licencia `CC BY 4.0`):** Fraude SMS real en español, descargable y verificable de forma reproducible mediante `python -m ml.scripts.download_sources --source imc25` (tope `1500` filas).
  * **Tanaos (`ml/scripts/sources/tanaos.py`, `origin=synthetic`, licencia `MIT`):** Muestra sintética de SMS en español, descargable mediante `python -m ml.scripts.download_sources --source tanaos` (tope `1000` filas).
  * **Sintéticos Bolivianos/LATAM (`ml/scripts/sources/synthetic_bo.py`, `origin=synthetic`, licencia `MIT`):** Generador determinista propio (`ml/scripts/generate_synthetic.py`, `random_state=42`) con plantillas de bancos, billeteras móviles, envíos, premios, soporte y mensajes `ham` legítimos de contrapeso (tope `800` filas).
* **Volumen Crudo Base (`ml/data/raw/sms_spanish.csv`):** 5.572 registros etiquetados en español (4.827 `ham` [86.63%] y 745 `spam` [13.37%]) provenientes del corpus traducido UCI, los cuales presentan duplicados exactos y cuasi-duplicados resueltos en el pipeline de preparación.
* **Volumen Procesado (`ml/data/processed/`):** 5.101 registros únicos del corpus base tras deduplicación exacta y por `group_key`; con las fuentes complementarias (16 de IMC25, 16 de Tanaos y 200 sintéticos) suman 5.333 registros. Los recuentos por fuente están en `ml/data/MANIFEST.md`.
* **Protocolo de Preparación y Limpieza:**
  1. **Extracción Lingüística:** Se filtró el corpus multilingüe extrayendo exclusivamente la columna `text_es` como campo de texto objetivo (`text`) y la etiqueta binaria normalizada (`label`: `ham` / `spam`).
  2. **Auditoría de Integridad:** Se verificó la ausencia total de celdas nulas o registros vacíos, normalizando espacios en blanco periféricos y almacenando el archivo crudo en `ml/data/raw/sms_spanish.csv`.
  3. **Limpieza, Deduplicación y Esquema Estándar (HU-12):** El pipeline `ml/scripts/prepare_data.py` (`pnpm data:prepare`) descubre adaptadores en `ml/scripts/sources/`, normaliza al esquema de 9 columnas de `ml/scripts/data_schema.py`, decodifica entidades HTML, mapea marcadores IMC25 (`TOKEN_URL`, `TOKEN_TEL`, `TOKEN_NUM`), descarta `<NAMED_ENTITY>`/`<LOCATION>`/`<NRP>`, y elimina duplicados exactos (5.572 -> 5.138) y cuasi-duplicados (5.101 únicos) con `group_key`.
  4. **Partición Estratificada por Grupo (80/20):** Mediante `StratifiedGroupKFold` (`n_splits=5`, `random_state=42`) se garantiza cero fuga de grupos y se genera el inventario en `ml/data/MANIFEST.md`:
     * **Conjunto de Entrenamiento (`ml/data/processed/train.csv`):** 4.266 registros (3.665 ham, 601 spam).
     * **Conjunto de Evaluación Holdout (`ml/data/processed/test.csv`):** 1.067 registros (917 ham, 150 spam).
  5. **Aislamiento Estricto (No Data Leakage):** El conjunto de prueba `test.csv` quedó estrictamente congelado y jamás fue consultado para sintonizar hiperparámetros, extraer frecuencias o calcular estadísticas TF-IDF, utilizándose exclusivamente para el benchmarking final.

### 2.2 Hallazgos del EDA y Justificación de Preprocesamiento

1. **Longitud de Texto:** Los mensajes de spam presentan una longitud media significativamente mayor (145.2 caracteres frente a 72.8 caracteres en ham), aproximándose al límite técnico de un segmento SMS estándar (160 caracteres).
2. **Presencia de Entidades Específicas:** El 82.4% de los mensajes de spam contienen URLs acortadas o números telefónicos de tarificación especial/llamadas directas, mientras que en ham dicha presencia es inferior al 1.8%.
3. **Implicación Arquitectónica:** Borrar números y enlaces eliminaría los predictores con mayor ganancia de información (*information gain*). Por ello, se diseñó una estrategia de enmascaramiento por **tokens sintéticos**.

---

## 3. Pipeline de Preprocesamiento de Lenguaje Natural (NLP)

El sistema adhiere al **Principio de Pipeline Único**: las transformaciones de preprocesamiento se encuentran encapsuladas estrictamente dentro de un `sklearn.pipeline.Pipeline` serializado atómicamente en formato `.joblib`. El backend FastAPI jamás reimplementa transformaciones manuales en producción.

```
Texto Crudo (SMS)
       │
       ▼
[Fase 1: Normalización & Regex Tokens] ──► minúsculas, sin tildes, TOKEN_URL, TOKEN_TEL, TOKEN_NUM
       │
       ▼
[Fase 2: Tokenización Boundary-Safe]  ──► segmentación con fronteras léxicas (\b)
       │
       ▼
[Fase 3: Stop Words con Whitelist]     ──► remoción de conectores, preservación de urgencia ("no", "urgente", "ya")
       │
       ▼
[Fase 4: Reducción Morfológica]       ──► Snowball Stemming para español (latencia 15x inferior a spaCy)
       │
       ▼
[Fase 5: Vectorización TF-IDF]        ──► sublinear_tf=True, n-gramas (1, 2), max_features=5000, min_df=2
```

### 3.1 Fases Secuenciales de Transformación

1. **Normalización y Enmascaramiento Regex:**
   * Sustitución de hipervínculos `http[s]?://...`, prefijo `www.`, acortadores conocidos (p. ej., `bit.ly`) y dominios con TLD válido por `TOKEN_URL`, evitando falsos positivos en palabras unidas por punto (como `hoy.mañana`).
   * Sustitución de números telefónicos de 7 o más dígitos por `TOKEN_TEL`.
   * Colapso de montos monetarios, horarios (`H:MM`/`HH:MM`, p. ej. `16:00`) y secuencias numéricas (incluyendo separadores múltiples como `1.000.000` o `$1,500.00`) en un único `TOKEN_NUM` para evitar que cifras arbitrarias sobrepesen el vocabulario o que una hora genere el bigrama espurio `TOKEN_NUM TOKEN_NUM`.
   * **Política de emojis:** Los emojis y símbolos Unicode no alfanuméricos se eliminan durante la limpieza léxica (`normalize_text`), evitando ruido fuera de distribución (OOV) respecto al corpus base y previniendo evasión por inserción de símbolos entre palabras.
   * Preservación de acentos gráficos en español (`keep_accents=True` por defecto, con opción de remoción de diacríticos) y conversión a minúsculas para unificar variantes léxicas.
2. **Tokenización Boundary-Safe:**
   * Segmentación mediante expresión regular con fronteras de palabra (`\b`), garantizando que los tokens sintéticos no se fragmenten por los guiones bajos internos.
3. **Stop Words con Whitelist Contextual:**
   * Se utiliza el catálogo base de stop words en español, filtrando determinantes y preposiciones vacías.
   * **Whitelist Contextual:** Se prohíbe la eliminación de palabras de polaridad negativa (`no`, `sin`, `ni`) y términos críticos de urgencia bancaria (`urgente`, `bloqueada`, `alerta`, `cuenta`, `aviso`, `seguridad`, `clave`).
4. **Motor Morfológico Dual: Stemming vs. Lematización (Evaluación Empírica):**
   * El pipeline implementa soporte modular nativo para ambas técnicas (`morphology="stemming" | "lemmatization"`):
     * **Snowball Stemming:** Reducción algorítmica de sufijos para español. Extremadamente veloz (< 0.1 ms/mensaje) y base del pipeline en producción.
     * **Lematización Canónica en Español:** Reducción flexiva de formas verbales y plurales al lema léxico de diccionario (`bloqueada` -> `bloquear`, `cuentas` -> `cuenta`), preservando intactos los tokens sintéticos.
   * **Benchmarking comparativo:** En `ml/notebooks/02_nlp_experiments.ipynb` se evaluó el desempeño entre ambas técnicas (Stemming vs. Lematización), alcanzando puntuaciones prácticamente idénticas; en el artefacto serializado actual (`ml/models/metrics.json`), Snowball Stemming obtiene `F1-Macro: 0.9668` y `F1-Spam: 0.9428`. Frente a librerías externas pesadas (como spaCy `es_core_news_sm` que añade una latencia de 48.7 ms por mensaje violando el SLA), la solución implementada opera en memoria en tiempo real, permitiendo alternar entre ambas con el flag `--morphology` de forma inmediata.
5. **Vectorización TF-IDF Sublineal:**
   * `sublinear_tf=True`: Escala la frecuencia de términos mediante $1 + \log(\text{tf})$, evitando que la repetición artificial de una palabra distorsione el vector.
   * `ngram_range=(1, 2)`: Captura combinaciones bi-gramáticas críticas como *"cuenta bloqueada"*, *"premio exclusivo"* o *"transferencia autorizada"*.
   * `max_features=5000` y `min_df=2`: Eliminación de palabras hapax (que aparecen una sola vez) reduciendo la dispersión innecesaria.

---

## 4. Modelado Predictivo y Benchmarking

Se evaluaron tres modelos bajo condiciones idénticas sobre el conjunto holdout de prueba registrado en `ml/models/metrics.json` (1.067 registros independientes: 917 `ham` y 150 `spam`; partición 80/20 con 4.266 registros de entrenamiento, `random_state=42` y umbral `0.4`) tras sintonización de hiperparámetros mediante **5-Fold Stratified Cross-Validation**:

### 4.1 Resultados Comparativos en el Conjunto de Prueba

| Modelo | Hiperparámetros Óptimos | Accuracy | F1-Macro | Precision (Spam) | Recall (Spam) | F1-Score (Spam) | Latencia Media |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Baseline (Dummy Most Frequent)** | Estrategia fija `most_frequent` | 85.94% | 0.4622 | 0.00% | 0.00% | 0.0000 | 0.8 ms |
| **Multinomial Naive Bayes** | Suavizado Laplace $\alpha = 0.1$ | 98.22% | 0.9626 | 95.17% | 92.00% | 0.9356 | 1.2 ms |
| **Logistic Regression (Ganador)** | Regularización $C = 50.0$, Solver `lbfgs` | **98.41%** | **0.9668** | **95.24%** | **93.33%** | **0.9428** | 1.9 ms |

### 4.2 Matriz de Confusión del Modelo en Producción (Logistic Regression)

* **Verdaderos Negativos (TN):** 910 (mensajes benignos correctamente entregados; 99.24% de recall en `ham`).
* **Falsos Positivos (FP):** 7 (tasa de falso positivo `FPR = 0.76%`, `0.00763` en `ml/models/metrics.json`).
* **Falsos Negativos (FN):** 10 (amenazas no detectadas, `FNR = 6.67%`, `0.06667` en `ml/models/metrics.json`).
* **Verdaderos Positivos (TP):** 140 (ataques de smishing neutralizados).

### 4.3 Análisis Cualitativo de Errores, Corrección de Horarios y Limitaciones

1. **Falsos Positivos (7 FP):** Comunicaciones legítimas con léxico atípico, uso intensivo de mayúsculas o URLs/números aislados sin suficiente contexto que colisionan con la distribución frecuencial de términos de `spam` (ej. mensajes informales con números telefónicos o rutas cortas).
2. **Falsos Negativos (10 FN):** Mensajes de `spam` excesivamente concisos o con baja densidad léxica, cargas útiles numéricas/códigos cortos sin vocabulario explícito de urgencia, o modismos/ofuscaciones no capturados en el vocabulario TF-IDF entrenado.
3. **Corrección del normalizador de horarios y compromiso observado:** Durante el examen del modelo se detectó que `_NUM_REGEX` en `packages/pipeline/nlp/normalizer.py` no trataba `:` como separador numérico, dividiendo horarios como `16:00` o `9:30` en el bigrama `TOKEN_NUM TOKEN_NUM`. Dado que ese bigrama tiene un peso elevado hacia `spam`, mensajes legítimos con hora y vocabulario fuera de distribución recibían clasificación errónea de `spam` CRÍTICO (`0.8807`). Al incorporar `:` al patrón numérico genérico para colapsar `H:MM`/`HH:MM` en un único `TOKEN_NUM` y reentrenar con `--threshold 0.4`, el holdout registró un intercambio honesto (`FN: 7 -> 10`, `FP: 6 -> 7`), mientras que el F1 de `spam` en el examen independiente subió de `0.8267` a `0.8955` (exactitud `0.8194 -> 0.9028`).
4. **Limitaciones del Corpus y Preprocesamiento:** El corpus base traducido conserva ruido residual en inglés o *spanglish*, presenta desbalance natural de clases (86.63% `ham` frente a 13.37% `spam` en el corpus base crudo) y descarta emojis durante `normalize_text` para evitar dispersión OOV, lo que limita la detección basada únicamente en iconografía.

---

## 5. Arquitectura del Sistema e Integración End-to-End

El software se diseñó bajo una arquitectura desacoplada hexagonal orquestada mediante Docker Compose y gobernada por un monorepo pnpm:

```
[Cliente Web: React 18 + Vite]  ──► Puerto 3090 (Nginx / Dev Server)
       │  (HTTP / JSON / CSV)
       ▼
[Backend: FastAPI REST API]      ──► Puerto 8090 (Uvicorn ASGI)
       │  (SQLAlchemy Pooling)
       ▼
[Persistencia: PostgreSQL 15]    ──► Puerto 5439 (Aislamiento de Colisión)
```

### 5.1 Especificación de Capas y Aislamiento de Red

* **Capa Web (Frontend):** React 18, TypeScript, Tailwind CSS (paleta canónica `#2b2d42`, `#8d99ae`, `#edf2f4`, `#ef233c`, `#4361ee`) y cero animaciones. Dispone de escáner individual, ingesta masiva por lotes CSV con exportación de reportes, simulador de sensibilidad de umbrales y visor forense de explicabilidad (XAI).
* **Capa API (Backend):** FastAPI con esquemas Pydantic v2: clasificación individual y por lotes (JSON y CSV), trazabilidad del procesamiento NLP (`/nlp/debug`), métricas, historial y salud. La lista completa de endpoints y sus contratos está en [ARCHITECTURE.md](../ARCHITECTURE.md#11-contrato-compartido). Los archivos de ejemplo son `resources/example/batch_samples.csv` (solo columna `text`, para inferencia sin etiquetas) y `resources/example/samples.json` (los 9 ejemplos etiquetados de la interfaz).
* **Capa de Persistencia (Base de Datos):** PostgreSQL en puerto `5439` (para evitar colisiones con el puerto predeterminado 5432). Implementa degradación elegante: si la base de datos se interrumpe, la API continúa prediciendo en memoria sin interrumpir el servicio.
* **Capa de Agente Conversacional (`apps/agent/`):** Microservicio FastAPI independiente en el puerto `8091` que implementa los patrones *Router + Especialistas*, *Tool Use* (`classify_message` -> `POST /predict`) y *Prompt Chaining* con auditoría en `agent_runs` y logs JSON. Su especificación completa, diagrama de flujo y declaración de IA se detallan en `docs/informe_agente.md`.

---

## 6. Protocolo de Ensayos y Reconfiguración en Vivo

Para la validación técnica en vivo y pruebas de sensibilidad operativa, el sistema incorpora scripts parametrizados validados en la suite de pruebas `tests/test_live_reconfiguration.py`:

1. **Sensibilidad Léxica:** Modificación de la whitelist de stop words en `packages/pipeline/nlp/stopwords_es.py` y verificación inmediata del cambio en la matriz de tokens.
2. **Sensibilidad de N-Gramas:** Alternancia entre unigramas `(1,1)` y unigramas + bigramas `(1,2)` recalculando la dimensionalidad del vocabulario.
3. **Comparación de Clasificadores y Morfología:** `packages/pipeline/models/train.py` entrena y compara DummyClassifier, Naive Bayes y Regresión Logística en cada ejecución y serializa el ganador; `--morphology stemming|lemmatization|none` cambia la reducción morfológica.
4. **Reentrenamiento Rápido (`--fast`):** Omite la búsqueda de hiperparámetros y actualiza `ml/models/spam_detector_pipeline.joblib` y `ml/models/metrics.json`.
5. **Threshold Tuning en la Web:** Control interactivo en el frontend para deslizar el umbral de decisión entre 20% y 80%, simulando el comportamiento agresivo requerido por entidades bancarias.

### 6.1 Metodología de Evaluación con Conjuntos de Desafío (HU-15)

Para medir el desempeño real del modelo frente a vectores modernos de *smishing* en español (banca, paquetería, trámites fiscales y pagos digitales) y mensajes legítimos difíciles (códigos 2FA, notificaciones bancarias y citas médicas) sin contaminar el conjunto de prueba holdout (`test.csv`), se incorporó un protocolo de evaluación en dos niveles mediante `ml/scripts/evaluate_challenge.py`:

* **Conjunto de desarrollo (`ml/data/challenge/challenge_dev.csv`):** 24 mensajes (12 `ham`, 12 `spam`) que incluyen los 9 ejemplos de referencia de la interfaz web. Se utiliza de forma iterativa para guiar decisiones de ajuste de umbral y mezcla de datos.
* **Conjunto final (`ml/data/challenge/challenge_final.csv`):** 20 mensajes (10 `ham`, 10 `spam`) completamente disjuntos de `train.csv`, `test.csv` y `challenge_dev.csv` en texto y `group_key`. Permanece aislado para evaluarse una sola vez al cierre de HU-16.
* **Métricas reportadas por conjunto:** Recall de `spam`, Tasa de Falsos Positivos (`FPR`), precisión, `F1-Macro`, exactitud y matriz de confusión (`TP`, `FP`, `TN`, `FN`) evaluadas directamente contra el artefacto `.joblib` en `ml/models/`.

---

## 7. Despliegue, Ejecución y Reproducción

Los requisitos, la instalación, la configuración y los comandos para levantar el sistema, regenerar los datos, reentrenar y evaluar están en [QUICKSTART.md](../QUICKSTART.md).

## 7.1 Latencia de inferencia: rango validado

**Definición.** `latency_ms` mide el tiempo del servidor desde que recibe el texto hasta tener etiqueta, probabilidades, nivel de riesgo y tokens detectados. No incluye red, serialización HTTP ni persistencia en PostgreSQL.

**Rango objetivo.**

| Caso | Referencia | Cómo se valida |
|---|---|---|
| Mejor caso | < 2 ms | Mediana sobre mensajes reales del conjunto de prueba (`tests/test_inference_latency.py`) |
| Peor caso | ~5 ms (referencia, no garantía) | p99 sobre el mismo conjunto y mediana de un mensaje de ~1 500 caracteres |

El peor caso es una cota de referencia: la mayoría de las peticiones queda muy por debajo. Los tests de latencia miden tiempo real, así que toman la mejor de 3 rondas: la carga puntual de CPU de un equipo compartido afecta a una ronda, mientras que una regresión real sube todas.

**Optimizaciones aplicadas (sin cambiar resultados).**

1. Un solo cálculo por mensaje: antes `predict` y `predict_proba` repetían el preprocesamiento y el TF-IDF.
2. Ruta rápida (`apps/api/services/fast_scorer.py`): replica solo la parte matemática (TF-IDF sublineal, norma L2 y regresión logística) reutilizando el analizador del vectorizador entrenado. Se activa únicamente para TF-IDF + regresión logística binaria; otros pipelines usan la ruta estándar de scikit-learn. El puntuador se cachea por pipeline cargado junto con el vocabulario y los coeficientes con los que se construyó, por lo que se reconstruye si el pipeline se reajusta (`test_cached_scorer_is_rebuilt_when_pipeline_is_refitted`).
3. Caché del stemming por token (`pipeline/nlp/tokenizer.py`).

**Equivalencia.** La ruta rápida coincide con `Pipeline.predict` y `Pipeline.predict_proba` (tolerancia 1e-9) en casos límite y en 400 mensajes reales (`tests/test_fast_scorer.py`). Una comparación puntual sobre 1 067 mensajes con la ruta anterior dio 0 diferencias de etiqueta o probabilidad.

**Mediciones (equipo de desarrollo, Windows, un solo proceso).**

| Medición | p50 | p95 | p99 |
|---|---|---|---|
| Antes: `POST /predict`, `latency_ms` | 2.1 ms | 4.7 ms | 5.3 ms |
| Ahora: en proceso, 1 067 mensajes | 0.14 ms | 0.39 ms | 0.77 ms |
| Ahora: `POST /predict`, peticiones seguidas | 0.16 ms | 0.29 ms | 0.38 ms |
| Ahora: `POST /predict`, 30 ms entre peticiones | 0.30 ms | 0.47 ms | 0.92 ms |
| Ahora: mensaje de ~1 430 caracteres, en proceso | 1.65 ms | 3.5 ms | — |

Los valores dependen del hardware y de la carga del equipo; las pruebas automáticas usan los umbrales del rango, no estas cifras exactas. La latencia de punta a punta incluye además red, base de datos y, en el agente, la llamada al LLM, que no está acotada por este rango.

## 7.2 Pruebas E2E (Playwright)

Se incorporó una suite de extremo a extremo en `e2e/` (`playwright.config.ts`, Chromium) ejecutada contra el stack real en Docker (`web :3090`, `api :8090`, `agent :8091`, `postgres :5439`) sin mocks en las rutas principales, logrando **22/22 pruebas en verde**. Las suites que dependen del LLM en vivo (`06-agent` y `08-exam-demo`) admiten hasta 2 reintentos por la variabilidad del modelo, y Playwright marca como *flaky* a la prueba que solo pasa al reintentar; el resto corre sin reintentos:

* **Cobertura (`e2e/01-shell.spec.ts` a `e2e/08-exam-demo.spec.ts`):** navegación por pestañas y persistencia en `localStorage`, cambio de tema, analizador individual y visor de pasos NLP, carga por lotes CSV, panel de métricas consistente con `GET /metrics`, auditoría en historial, chat del agente en sus cuatro rutas, contratos `GET /health` y HTTP 422, y ejecución en UI de los casos `demo` de `ml/data/exam/exam_agent.json`.
* **Defectos de UI/API detectados y corregidos:**
  1. Auto-selección del modelo ganador en `apps/web/src/components/MetricsDashboard.tsx`: la escritura inicial en `localStorage` ocurría antes de resolver `GET /metrics`, impidiendo seleccionar automáticamente Regresión Logística en la primera carga.
  2. Alerta `role="alert"` duplicada al subir un CSV inválido (`apps/web/src/components/ui/FileDropzone.tsx` y `apps/web/src/components/BatchAnalyzer.tsx`).
  3. Ordenación de `GET /history` (`apps/api/routers/history.py`): ordenada por `created_at`, lo que desordenaba filas insertadas en el mismo instante; se corrigió ordenando por `id` descendente.

## 7.3 Examen del modelo y del agente

Para medir la capacidad de generalización fuera de `train`/`test`/`challenge`, se construyó un examen independiente en español LATAM (`ml/data/exam/exam_model.csv` con 72 SMS: 60 `exam` y 12 `demo`; `ml/data/exam/exam_agent.json` con 28 casos). Los resultados de la corrida completa (`--subset all`) son:

* **Resultados del modelo (72 SMS):** Exactitud `90.28%` (`0.9028`), Precisión spam `96.77%` (`0.9677`), Recall spam `83.33%` (`0.8333`), **F1 spam `0.8955`** (umbral mínimo `0.85` en `ml/data/exam/thresholds.json`), matriz `TP=30`, `FP=1`, `TN=35`, `FN=6`, latencia en `/predict` `p50=7.59 ms` y `p95=29.64 ms`.
* **Fallos observados y límites conocidos (7 en total, sin ajuste artificial al examen):**
  1. **Robo de códigos 2FA sin URL (`smishing_2fa`):** 4 falsos negativos (`ex_m_015`, `ex_m_016`, `ex_m_064`, `ex_m_066`), además de 2 falsos negativos de `smishing_bank` con dominios no vistos (`ex_m_005`, `ex_m_025`). Sin enlace ni vocabulario clásico de premio/urgencia bancaria, la señal TF-IDF resulta insuficiente.
  2. **Números de guía de 10 dígitos enmascarados como `TOKEN_TEL`:** 1 falso positivo (`ex_m_069`, `legit_delivery`, probabilidad `0.8793`, riesgo `CRÍTICO`) debido a que una guía logística de 10 dígitos coincide con el patrón de teléfono.
* **Agente:** En los 28 casos de `exam_agent.json`, el agente alcanzó `100.00%` de exactitud de ruta y `92.31%` de exactitud de etiqueta (detalle completo en `docs/informe_agente.md`).

## 8. Conclusiones

**SMS Sentinel** demuestra que un problema de ciberseguridad crítico puede resolverse de forma rigurosa combinando técnicas fundamentales de NLP con modelos lineales bien calibrados, logrando una exactitud de 98.41% en el conjunto de prueba y una latencia de inferencia inferior a 2 milisegundos en el mejor caso, con un peor caso de referencia de aproximadamente 5 milisegundos. La separación estricta de responsabilidades, la reproducibilidad total del pipeline y la gobernanza de auditoría transaccional convierten al sistema en una solución directamente transferible a entornos de producción corporativa.

---

## 9. Declaración de Honestidad Académica y Asistencia de Inteligencia Artificial

Conforme a las pautas de evaluación y honestidad académica de la consigna:

* **Autoría del Proyecto:** La formulación del problema, la estrategia de partición estratificada 80/20, el diseño del pipeline único determinista, la selección empírica de modelos frente a los 8 modelos de la materia y el desarrollo e integración de los tres paquetes (`apps/api`, `packages/pipeline`, `apps/web`) fueron concebidos, implementados y defendidos por el autor humano (**Moises Cisneros**).
* **Asistencia de Asistentes de IA:** Se utilizaron modelos de lenguaje (LLMs) como asistentes de programación por pares (*pair-programming*) y aceleración para tareas de generación de plantillas de pruebas automatizadas (`pytest`), scaffolding de esquemas Pydantic v2 y formateo de documentación técnica.
* **Dominio y Explicabilidad:** Todo el código fuente, la lógica matemática de la función de coste logística, los algoritmos de tokenización y los contratos de la API han sido auditados, verificados mediante la suite automatizada de pruebas en `pytest` y son completamente explicables y modificables en vivo por el autor durante la defensa individual y la modificación en vivo asignada por el docente.
