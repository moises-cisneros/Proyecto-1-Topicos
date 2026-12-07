# Sistema de Diseño

Define la identidad visual, los tokens, los componentes y las vistas de la interfaz web. No describe código, endpoints ni tipos de datos: solo qué se ve, cómo se comporta y con qué base se construye.

---

## 1. Principios

1. **Plano y sobrio.** Solo colores sólidos: sin degradados ni sombras difusas. El movimiento es solo funcional (retroalimentación breve de estado) y nunca decorativo: ver la sección 4.1.
2. **Dos modos.** Claro y oscuro, ambos con contraste WCAG 2.1 AA verificado (sección 3.6).
3. **El rojo es solo amenaza.** `#ef233c` y sus derivados nunca se usan para acciones, errores de sistema ni decoración.
4. **Claridad antes que densidad.** Una acción primaria por vista, jerarquía tipográfica corta y estados siempre explícitos (vacío, cargando, error, resultado).
5. **Lo técnico en monoespaciada.** Tokens, probabilidades, pesos, identificadores y marcas de tiempo usan la fuente técnica.
6. **Reutilizar antes de crear.** Se parte de shadcn/ui (sección 5); solo se construyen componentes propios cuando shadcn no tiene equivalente.

---

## 2. Base técnica del sistema de diseño

| Elemento                  | Decisión                                                                                                                                                                                                                                                                    |
| :------------------------ | :-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Biblioteca de componentes | shadcn/ui (componentes copiados al proyecto, sobre Radix UI)                                                                                                                                                                                                                |
| Estilos                   | Tailwind CSS 3.4 con variables CSS; modo oscuro por clase                                                                                                                                                                                                                   |
| Iconos                    | lucide-react, trazo de 1.5 px, tamaños 16 / 20 / 24                                                                                                                                                                                                                         |
| Variables de shadcn       | Se redefinen con los tokens de este documento (sección 3.7); no se usa ninguna paleta por defecto de shadcn                                                                                                                                                                 |
| Animaciones de shadcn     | Se conservan las que son retroalimentación funcional (aparición y cierre con desvanecimiento, cambio de color, avance de progreso, giro del indicador de carga). Se eliminan las decorativas definidas en la sección 4.1 (deslizamientos amplios, zoom de entrada, rebotes) |
| Foco                      | Siempre visible (sección 3.5); nunca se elimina el contorno                                                                                                                                                                                                                 |

---

## 3. Tokens

### 3.1. Paleta base

Fuente: [Coolors](https://coolors.co/2b2d42-8d99ae-edf2f4-ef233c-4361ee).

| Hex       | Nombre           | Rol                                               |
| :-------- | :--------------- | :------------------------------------------------ |
| `#2b2d42` | Space Cadet      | Superficie oscura y texto principal en modo claro |
| `#8d99ae` | Cool Gray        | Bordes, separadores y texto secundario            |
| `#edf2f4` | Anti-Flash White | Lienzo claro y texto principal en modo oscuro     |
| `#ef233c` | Red Pantone      | Amenaza (bordes y rellenos)                       |
| `#4361ee` | Tech Blue        | Acción primaria, foco y elementos activos         |

La paleta base no basta por sí sola para texto: varios pares no alcanzan 4.5:1 (por ejemplo, `#4361ee` sobre `#2b2d42` da 2.69 y `#ef233c` sobre `#2b2d42` da 3.20). Por eso existen las variantes de texto de las secciones 3.2 y 3.3.

### 3.2. Superficies, bordes y texto

| Token            | Oscuro            | Claro             | Uso                                                                               |
| :--------------- | :---------------- | :---------------- | :-------------------------------------------------------------------------------- |
| `canvas`         | `#1e2030`         | `#edf2f4`         | Fondo de la aplicación                                                            |
| `card`           | `#2b2d42`         | `#ffffff`         | Tarjetas, paneles, popovers                                                       |
| `subtle`         | `#232537`         | `#f4f7f8`         | Campos de texto, filas alternas, bloques de código                                |
| `border-subtle`  | `#8d99ae` al 30 % | `#8d99ae` al 40 % | Divisores y bordes decorativos                                                    |
| `border-control` | `#8d99ae`         | `#6b778c`         | Bordes de inputs, selects y botones de contorno (contraste de interfaz 3:1 o más) |
| `text-primary`   | `#edf2f4`         | `#2b2d42`         | Títulos y cuerpo                                                                  |
| `text-secondary` | `#8d99ae`         | `#576275`         | Descripciones y etiquetas                                                         |
| `text-muted`     | `#a9b4c6`         | `#5f6b80`         | Metadatos y marcadores de posición                                                |
| `link`           | `#8da2ff`         | `#3a56d4`         | Enlaces y pestaña activa como texto                                               |

### 3.3. Acción y estado

| Token           | Oscuro    | Claro     | Uso                                         |
| :-------------- | :-------- | :-------- | :------------------------------------------ |
| `primary`       | `#4361ee` | `#4361ee` | Botón primario; texto sobre él `#ffffff`    |
| `primary-hover` | `#3751d8` | `#3751d8` | Hover del botón primario                    |
| `danger`        | `#d00a27` | `#d00a27` | Botón destructivo; texto sobre él `#ffffff` |
| `danger-hover`  | `#c8102e` | `#c8102e` | Hover del botón destructivo                 |
| `threat-fill`   | `#3a1017` | `#ffebee` | Fondo de elementos de amenaza               |
| `threat-border` | `#ef233c` | `#ef233c` | Borde y marcas de amenaza                   |
| `threat-text`   | `#ff6b7d` | `#b3122a` | Texto de amenaza                            |
| `safe-fill`     | `#1c2e28` | `#e8f0fe` | Fondo de elementos legítimos                |
| `safe-border`   | `#8d99ae` | `#8d99ae` | Borde de elementos legítimos                |
| `safe-text`     | `#a8dadc` | `#2b2d42` | Texto de elementos legítimos                |

Nivel de riesgo (mensajes): **BAJO** usa `safe-*`; **MEDIO** usa `subtle` con borde `#4361ee` y texto `text-primary`; **CRÍTICO** usa `threat-*`. El error de sistema (red caída, servicio no disponible) nunca usa rojo de amenaza: usa `subtle` con borde `border-control` e icono de advertencia.

### 3.4. Tipografía

| Familia | Fuentes                              | Uso                             |
| :------ | :----------------------------------- | :------------------------------ |
| UI      | Inter, system-ui, sans-serif         | Texto general                   |
| Técnica | JetBrains Mono, Fira Code, monospace | Tokens, números, JSON, métricas |

| Nivel             | Tamaño / interlineado | Peso | Uso                                    |
| :---------------- | :-------------------- | :--- | :------------------------------------- |
| Display           | 30 / 36 px            | 700  | Título de la aplicación                |
| Título de vista   | 24 / 32 px            | 700  | Encabezado de cada vista               |
| Título de tarjeta | 20 / 28 px            | 600  | Tarjetas y secciones                   |
| Cuerpo            | 16 / 24 px            | 400  | Texto principal                        |
| Cuerpo pequeño    | 14 / 20 px            | 400  | Tablas y descripciones                 |
| Etiqueta técnica  | 12 / 16 px            | 500  | Badges, chips, pesos, marcas de tiempo |

### 3.5. Espaciado, radios, bordes y foco

- **Espaciado (base 4 px):** 4, 8, 12, 16, 24, 32, 48.
- **Radios:** 6 px controles (botón, input, badge); 12 px tarjetas y paneles; 9999 px solo para avatares.
- **Borde:** 1 px en todos los componentes; 2 px solo para el estado activo y el foco.
- **Foco:** contorno de 2 px con desplazamiento de 2 px; color `#8da2ff` en oscuro y `#4361ee` en claro.
- **Elevación:** ninguna. La jerarquía se logra con superficie y borde.
- **Puntos de quiebre:** 640, 768, 1024 y 1280 px. Ancho máximo del contenido: 1152 px.

### 3.6. Contraste verificado (WCAG 2.1 AA)

Relaciones calculadas con la fórmula de luminancia relativa de WCAG. Texto normal exige 4.5; componentes de interfaz exigen 3.

| Par                                                |   Relación    | Resultado         |
| :------------------------------------------------- | :-----------: | :---------------- |
| `text-primary` sobre `canvas` (oscuro / claro)     | 14.26 / 11.95 | Cumple            |
| `text-primary` sobre `card` (oscuro / claro)       | 11.95 / 13.49 | Cumple            |
| `text-secondary` sobre `card` (oscuro / claro)     |  4.69 / 6.16  | Cumple            |
| `text-muted` sobre `canvas` (oscuro / claro)       |  7.69 / 4.77  | Cumple            |
| `text-muted` claro sobre `card`                    |     5.38      | Cumple            |
| `link` sobre `canvas` oscuro / `card` claro        |  6.70 / 6.07  | Cumple            |
| `#ffffff` sobre `primary`                          |     5.02      | Cumple            |
| `#ffffff` sobre `danger`                           |     5.59      | Cumple            |
| `threat-text` sobre `threat-fill` (oscuro / claro) |  6.04 / 6.05  | Cumple            |
| `safe-text` sobre `safe-fill` (oscuro / claro)     | 9.33 / 11.77  | Cumple            |
| `border-control` sobre `card` (oscuro / claro)     |  4.69 / 4.52  | Cumple (interfaz) |
| `threat-border` sobre `card` oscuro                |     3.20      | Cumple (interfaz) |
| Foco sobre `card` oscuro / `canvas` claro          |  5.62 / 4.45  | Cumple (interfaz) |

Prohibido usar sin variante: `#ef233c` como texto, `#4361ee` como texto sobre fondos oscuros, `#8d99ae` como texto sobre fondo blanco y `#ffffff` sobre `#ef233c`.

### 3.7. Mapeo a las variables de shadcn/ui

| Variable de shadcn                       | Token de este documento        |
| :--------------------------------------- | :----------------------------- |
| `background` / `foreground`              | `canvas` / `text-primary`      |
| `card` / `card-foreground`               | `card` / `text-primary`        |
| `popover` / `popover-foreground`         | `card` / `text-primary`        |
| `primary` / `primary-foreground`         | `primary` / `#ffffff`          |
| `secondary` / `secondary-foreground`     | `subtle` / `text-primary`      |
| `muted` / `muted-foreground`             | `subtle` / `text-muted`        |
| `accent` / `accent-foreground`           | `subtle` / `text-primary`      |
| `destructive` / `destructive-foreground` | `danger` / `#ffffff`           |
| `border`                                 | `border-subtle`                |
| `input`                                  | `border-control`               |
| `ring`                                   | color de foco (3.5)            |
| `radius`                                 | 6 px (las tarjetas usan 12 px) |

Variables adicionales propias: `threat-*`, `safe-*`, `link`, `text-secondary`.

---

## 4. Patrones transversales

| Patrón                   | Regla                                                                                                                                                                                   |
| :----------------------- | :-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Carga                    | Controles deshabilitados más un indicador: texto ("Analizando…") con `Spinner` en acciones breves, `Progress` en procesos con avance conocido (lote) y `Skeleton` en carga de contenido |
| Vacío                    | Icono de 24 px, una frase y, si aplica, una acción sugerida                                                                                                                             |
| Error de sistema         | Bloque `Alert` neutro con icono de advertencia, causa en una línea y botón "Reintentar"                                                                                                 |
| Resultado de amenaza     | Tarjeta con `threat-fill`, borde `threat-border` y texto `threat-text`; el icono acompaña siempre al color (el color nunca es la única señal)                                           |
| Resultado legítimo       | Tarjeta con `safe-fill`, borde `safe-border` y texto `safe-text`                                                                                                                        |
| Aviso breve              | `Toast` (Sonner) abajo a la derecha; dura 4 s, se puede cerrar y no sustituye a un `Alert` cuando el mensaje debe permanecer                                                            |
| Confirmación destructiva | `Dialog` con título, consecuencia y botones "Cancelar" y acción en `danger`                                                                                                             |
| Texto en botones         | Verbo en infinitivo ("Analizar", "Descargar", "Limpiar")                                                                                                                                |
| Números                  | Probabilidades con un decimal en porcentaje; latencias en ms con un decimal; fuente técnica                                                                                             |
| Teclado                  | Todo es operable con teclado; el orden de tabulación sigue el orden visual                                                                                                              |
| Movimiento               | Solo el permitido en la sección 4.1; con `prefers-reduced-motion` se elimina toda transición y el indicador de carga pasa a texto                                                       |

### 4.1. Movimiento

| Permitido (funcional)                                                                 | Prohibido (decorativo)                                                               |
| :------------------------------------------------------------------------------------ | :----------------------------------------------------------------------------------- |
| Transición de color, borde u opacidad de hasta 150 ms (hover, foco, selección)        | Degradados de cualquier tipo, incluso en animaciones (brillo recorriendo, `shimmer`) |
| Aparición y cierre con desvanecimiento de hasta 150 ms (`Dialog`, `Tooltip`, `Toast`) | Deslizamientos amplios, zoom de entrada, rebotes, resortes y rotaciones decorativas  |
| Avance de `Progress` y giro del `Spinner`                                             | Parallax, desplazamiento animado, efectos de pulso, resplandor o confeti             |
| `Skeleton` en reposo o con variación suave de opacidad                                | Animaciones que se repiten sin que haya una carga en curso                           |
| Plegado y desplegado de `Collapsible` de hasta 150 ms                                 | Cualquier animación mayor de 200 ms                                                  |

---

## 5. Componentes

### 5.1. Base de shadcn/ui

Se adoptan tal cual (con los tokens de la sección 3 y sin animaciones):

| Componente shadcn | Variantes y tamaños definidos                                                                                  | Usos en el sistema                                                |
| :---------------- | :------------------------------------------------------------------------------------------------------------- | :---------------------------------------------------------------- |
| `Button`          | `primary`, `secondary`, `outline`, `ghost`, `danger`, `icon`; tamaños `sm` (32 px), `md` (40 px), `lg` (48 px) | Acciones, pestañas de navegación, chips                           |
| `Card`            | `default`, `subtle`, `threat`, `safe` (las dos últimas por estado)                                             | Contenedores de todas las vistas                                  |
| `Badge`           | `neutral`, `info`, `threat`, `safe`, `outline`                                                                 | Riesgo, ruta, estado de herramienta, tokens                       |
| `Textarea`        | Con contador y estado de error                                                                                 | Mensaje a analizar y compositor del chat                          |
| `Input`           | Texto y archivo                                                                                                | Filtros y carga de archivos                                       |
| `Label`           | Siempre asociada a su campo                                                                                    | Todos los formularios                                             |
| `Tabs`            | Horizontal con contenido                                                                                       | Navegación entre vistas y pasos del inspector                     |
| `Table`           | Cabecera fija, filas alternas con `subtle`                                                                     | Historial y resultados por lote                                   |
| `Alert`           | `neutral`, `threat`                                                                                            | Errores de sistema y avisos                                       |
| `Sonner` (toast)  | `neutral`, `success`, `error`                                                                                  | Confirmaciones breves (copiado, descarga lista, historial limpio) |
| `Progress`        | Determinado, con etiqueta de porcentaje                                                                        | Avance del análisis por lote                                      |
| `Skeleton`        | Línea, bloque y tarjeta                                                                                        | Carga de métricas, historial y resultados                         |
| `Dialog`          | Tamaños `sm` y `md`                                                                                            | Confirmaciones y detalle de un registro                           |
| `Collapsible`     | Con indicador de apertura                                                                                      | Argumentos y resultado JSON de una herramienta                    |
| `Tooltip`         | Solo texto corto                                                                                               | Iconos sin etiqueta                                               |
| `ScrollArea`      | Vertical                                                                                                       | Hilo de conversación y listas largas                              |
| `Separator`       | Horizontal y vertical                                                                                          | Divisiones dentro de tarjetas                                     |

Se agregan para retroalimentación: `Sonner` (toast), `Progress` y `Skeleton`. `Carousel` queda disponible pero ninguna vista lo usa por ahora.

### 5.2. Componentes propios (sin equivalente en shadcn)

| Componente        | Descripción                                                                          | Se construye sobre                   |
| :---------------- | :----------------------------------------------------------------------------------- | :----------------------------------- |
| `ProbabilityBar`  | Barra horizontal de 8 px con relleno sólido según la probabilidad y marca del umbral | `Progress` con tokens                |
| `RiskBadge`       | Insignia de nivel de riesgo (BAJO, MEDIO, CRÍTICO) con icono                         | `Badge`                              |
| `TokenChip`       | Marca técnica (`TOKEN_URL`, `TOKEN_TEL`, `TOKEN_NUM`) en fuente técnica              | `Badge` `outline`                    |
| `MetricTile`      | Valor grande, etiqueta y nota opcional                                               | `Card`                               |
| `ConfusionMatrix` | Cuadrícula de 2 × 2 con valores y etiquetas de cada cuadrante                        | `Card` y `Table`                     |
| `StepTabs`        | Pestañas numeradas ("01. Normalización") con contenido por paso                      | `Tabs`                               |
| `FileDropzone`    | Zona de carga de archivos con estado vacío, seleccionado y error                     | `Input` de archivo y `Card` `subtle` |
| `ThemeToggle`     | Alterna claro y oscuro y recuerda la elección                                        | `Button` `icon`                      |
| `EmptyState`      | Icono, frase y acción sugerida                                                       | `Card` `subtle`                      |

### 5.3. Componentes del asistente conversacional

| Componente       | Descripción                                                                                                                         | Se construye sobre       |
| :--------------- | :---------------------------------------------------------------------------------------------------------------------------------- | :----------------------- |
| `AgentChat`      | Contenedor de la vista: hilo, compositor y panel de traza                                                                           | `Card`, `Tabs`           |
| `ChatThread`     | Lista de mensajes con desplazamiento; anclada al último                                                                             | `ScrollArea`             |
| `ChatMessage`    | Mensaje del usuario (alineado a la derecha, `primary`) o del asistente (izquierda, `card`); incluye ruta y veredicto cuando existen | `Card`, `Badge`          |
| `ChatComposer`   | Campo de texto con contador `n / 1000` y botón "Enviar"                                                                             | `Textarea`, `Button`     |
| `PromptExamples` | Fila de chips que rellenan el compositor                                                                                            | `Button` `outline` `sm`  |
| `VerdictCard`    | Resultado del clasificador: etiqueta, `ProbabilityBar`, `RiskBadge`, `TokenChip` y acción "Ver preprocesamiento"                    | `Card` `threat` o `safe` |
| `RunTrace`       | Resumen de la última ejecución: ruta, modelo, latencia y lista de herramientas                                                      | `Card`, `Separator`      |
| `ToolCallItem`   | Una herramienta: nombre, estado, duración y argumentos y resultado plegables                                                        | `Collapsible`, `Badge`   |
| `RouteBadge`     | Insignia de la ruta elegida                                                                                                         | `Badge`                  |
| `AgentNotice`    | Aviso o error dentro del hilo                                                                                                       | `Alert`                  |

Mapa de rutas a insignias: `analyze` = `info`; `question` = `neutral`; `missing_info` = `neutral` con icono de ayuda; `out_of_scope` = `outline`; `tool_error` y `fallback` = `neutral` con icono de advertencia. Ninguna ruta usa `threat`; el rojo queda para el veredicto.

### 5.4. Reglas de composición

- Una vista tiene una sola acción `primary` visible a la vez.
- Los botones de la misma fila comparten tamaño.
- Un `Badge` nunca es clicable; si lo es, es un `Button` con aspecto de insignia.
- Las tarjetas anidadas usan `subtle` en la interior.
- El estado se comunica con color, icono y texto a la vez.

---

## 6. Estructura de la aplicación

### 6.1. Marco general

```
┌──────────────────────────────────────────────────────────────┐
│ Marca · Título                    [Estado del servicio] [Tema]│  56 px
├──────────────────────────────────────────────────────────────┤
│ [Analizador] [Métricas] [Historial] [Asistente]              │  pestañas
├──────────────────────────────────────────────────────────────┤
│                                                              │
│                  Contenido de la vista activa                │
│                                                              │
└──────────────────────────────────────────────────────────────┘
```

- La pestaña activa se usa con `primary`; las demás con `secondary`.
- La pestaña elegida persiste entre visitas.
- En pantallas menores de 768 px las pestañas se desplazan horizontalmente sin partir su texto.

### 6.2. Vista Analizador

Contiene tres bloques apilados:

1. **Análisis individual:** `Card` con `Textarea` (contador de caracteres y palabras), ejemplos rápidos y botón `primary` "Analizar". Debajo, el resultado: `VerdictCard` con `ProbabilityBar` y umbral, `RiskBadge`, latencia y `TokenChip` detectados.
2. **Análisis por lote:** `FileDropzone` (CSV) o lista de mensajes; al terminar, resumen (total, spam, legítimos) con `MetricTile`, `Table` de resultados y botones "Descargar CSV" y "Descargar JSON".
3. **Inspector de preprocesamiento:** `StepTabs` de cinco pasos: 01 Normalización, 02 Tokens, 03 Léxico activo, 04 Morfología, 05 Pesos TF-IDF. Todo el contenido en fuente técnica.

Estados: inicial (campo vacío y ejemplos), analizando, resultado (amenaza o legítimo), error de servicio.

### 6.3. Vista Métricas

- Fila de `MetricTile`: exactitud, precisión, exhaustividad, F1 y AUC.
- `ConfusionMatrix` del modelo en producción.
- Tabla comparativa de modelos evaluados y desglose por clase.
- Estados: cargando (`Skeleton`), datos, error de servicio.

### 6.4. Vista Historial

- Encabezado con título y control de cantidad de registros.
- `Table` con fecha, mensaje (recortado a una línea con el texto completo en `Tooltip`), etiqueta, probabilidad, riesgo y acción "Inspeccionar en el analizador".
- Estados: sin registros (`EmptyState`), registros, error.

### 6.5. Vista Asistente

Dos columnas desde 1024 px; una sola columna por debajo (la traza pasa debajo del hilo).

```
┌───────────────────────────────────────┬──────────────────────┐
│ Asistente                    [Limpiar]│ Última ejecución     │
│ ┌───────────────────────────────────┐ │  Ruta     [badge]    │
│ │ Mensaje del asistente             │ │  Modelo   nombre     │
│ │ Mensaje del usuario               │ │  Latencia 0.0 ms     │
│ │ Mensaje con VerdictCard           │ │  ─────────────────   │
│ └───────────────────────────────────┘ │  Herramientas        │
│ [chip ejemplo] [chip ejemplo] [chip]  │   ▸ classify_message │
│ ┌───────────────────────────────────┐ │                      │
│ │ Escribe un mensaje…       0/1000  │ │                      │
│ └───────────────────────────────────┘ │                      │
│                              [Enviar] │                      │
└───────────────────────────────────────┴──────────────────────┘
```

| Estado                  | Presentación                                                                        |
| :---------------------- | :---------------------------------------------------------------------------------- |
| Inicial                 | Mensaje de bienvenida del asistente y chips de ejemplo                              |
| Enviando                | Compositor deshabilitado y "Consultando al asistente…" con `Spinner`                |
| Análisis                | Mensaje con `VerdictCard` y `RouteBadge` `info`; traza con la herramienta ejecutada |
| Pregunta                | Texto del asistente; traza sin herramientas                                         |
| Datos faltantes         | Texto del asistente que pide el mensaje; el foco vuelve al compositor               |
| Fuera de alcance        | Texto del asistente con `RouteBadge` `outline`                                      |
| Fallo del clasificador  | `AgentNotice` neutro con la causa; sin `VerdictCard`; botón "Reintentar"            |
| Asistente no disponible | `AgentNotice` neutro con "Reintentar"; el texto escrito se conserva                 |
| Límite excedido         | El contador pasa a `threat-text` y "Enviar" se deshabilita                          |

Interacción:

- Enter envía; Mayús + Enter inserta salto de línea.
- Un chip de ejemplo rellena el compositor y no envía.
- "Ver preprocesamiento" abre el Inspector del Analizador con el texto analizado.
- "Limpiar" pide confirmación con `Dialog` si hay mensajes.
- El hilo conserva como máximo los últimos 6 turnos al enviar.
- El hilo anuncia mensajes nuevos con `aria-live="polite"`.

---

## 7. Accesibilidad

- Contraste según la sección 3.6; el color nunca es la única señal.
- Todos los controles tienen nombre accesible; los botones de icono llevan etiqueta.
- Los `Tabs` siguen el patrón WAI-ARIA (flechas para moverse, Tab para entrar al contenido).
- Los `Dialog` atrapan el foco y devuelven el foco al disparador al cerrar.
- Las tablas usan cabeceras con `scope` y una leyenda descriptiva.
- Objetivos táctiles de al menos 40 × 40 px en pantallas táctiles.
- Se admite zoom del 200 % sin pérdida de contenido ni desplazamiento horizontal en el texto.

---

## 8. Criterios de aceptación del diseño

- [ ] Ningún componente usa degradados ni sombras difusas, y el movimiento se limita a lo permitido en la sección 4.1.
- [ ] Los dos modos cumplen los contrastes de la sección 3.6.
- [ ] Toda pareja texto-fondo del sistema figura en la sección 3.6 o es una de ellas.
- [ ] Los componentes de la sección 5.1 provienen de shadcn/ui con los tokens de la sección 3.
- [ ] El rojo solo aparece en elementos de amenaza.
- [ ] Cada vista implementa todos sus estados.
- [ ] El foco es visible en todos los controles y todo es operable con teclado.
