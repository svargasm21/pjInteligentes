# Sistema de diseño de Gapwise (v1)

**Estado: dirección visual confirmada por el usuario (2026-12-08); maquetas pendientes de aprobación.**
Respuestas literales del usuario: estilo "Moderno y cálido (Recomendado)", color "Que lo proponga el
agente (Recomendado)", modo "Claro + oscuro automático (Recomendado)". Motivo del rediseño, también
literal: "no me gusta la interfaz de la pagina, se ve muy basica".

Archivos: este documento, [`tokens.css`](tokens.css), [`componentes.md`](componentes.md),
[`pantallas.md`](pantallas.md) y las maquetas en [`maqueta/index.html`](maqueta/index.html).

## 1. Concepto: "un cuaderno de idiomas cálido con un laboratorio detrás"

Gapwise se presenta como una app de idiomas actual: fondo crema, tarjetas blancas muy redondeadas,
un violeta tinta como color de marca y un acento mandarina para los momentos de logro (nivel, ejercicio
correcto). El nivel A1–C2 es el protagonista visual de cada resultado, siempre acompañado de su aviso de
estimación y de los datos que lo respaldan (probabilidades, palabras, modelo), para que el estudiante
sienta cercanía y el jurado vea rigor.

Por qué encaja:
- **Estudiantes (Laura, B1):** colores vivos pero sobrios, botones grandes, microanimaciones de
  logro y lenguaje directo; funciona en el móvil con barra de navegación inferior.
- **Jurado:** jerarquía clara, cifras con su intervalo de confianza, estados del motor de IA visibles y
  controlados, y el aviso de estimación tratado como una pieza de diseño, no como letra pequeña.
- **Demo en vivo:** el arranque en frío (1–2 min) se muestra como progreso con tiempo transcurrido, no
  como una pantalla muerta.

Qué cambia frente a la UI actual: hoy es un documento HTML con estilos mínimos (fondo blanco, azul
genérico, una sola columna, controles nativos sin agrupar). La propuesta añade identidad (logotipo,
color, tipografía redondeada en títulos), tarjetas, diseño a dos columnas en escritorio (entrada |
resultado), navegación inferior en móvil, indicador del motor siempre visible en la cabecera,
esqueletos de carga, feedback de ejercicios con color + icono + texto, y modo oscuro.

## 2. Paleta y contraste

Todos los valores viven en `tokens.css` (con `light-dark()`). Ratios calculados con la fórmula de
luminancia relativa de WCAG 2.x. Requisito: texto ≥ 4,5:1; elementos de interfaz y gráficos ≥ 3:1.

### Modo claro
| Token | Valor | Uso | Contraste |
|---|---|---|---|
| `--color-fondo` | `#FBF7F1` | Fondo de página (crema) | — |
| `--color-superficie` | `#FFFFFF` | Tarjetas | — |
| `--color-superficie-suave` | `#F5EFE7` | Campos, zonas secundarias | — |
| `--color-texto` | `#221C18` | Texto principal | 16,8:1 sobre superficie; 15,8:1 sobre fondo |
| `--color-texto-suave` | `#5E544C` | Texto secundario | 6,9:1 sobre fondo; 6,5:1 sobre superficie suave |
| `--color-borde-control` | `#8A7D72` | Borde de campos, casillas | 4,0:1 sobre superficie; 3,7:1 sobre fondo |
| `--color-primario` | `#4F3CC9` | Botón primario, enlaces, barras | 7,4:1 sobre blanco; 7,0:1 sobre fondo |
| `--color-sobre-primario` | `#FFFFFF` | Texto en botón primario | 7,4:1 (hover `#3F2DB0`: 9,5:1) |
| `--color-primario-suave` / `-texto` | `#EEEBFD` / `#3F2DB0` | Chips seleccionados, info | 8,1:1 |
| `--color-acento` | `#E2572B` | Solo gráfico/decorativo (anillo de logro, punto de marca) | 3,5:1 sobre fondo (gráfico) |
| `--color-acento-texto` | `#B4431A` | Texto en acento | 5,6:1 sobre blanco |
| `--color-exito` / `-fondo` | `#17663A` / `#E3F4E9` | Respuesta correcta | 6,1:1 |
| `--color-error` / `-fondo` | `#A8251B` / `#FDECEA` | Errores, respuesta incorrecta | 6,2:1 |
| `--color-aviso` / `-fondo` | `#7A4A00` / `#FFF3D6` | Avisos del sistema, aviso de estimación | 6,8:1 |
| `--color-motor-listo` | `#1F8A4C` | Punto "listo" | 4,4:1 |
| `--color-motor-encendiendo` | `#B76E00` | Punto "encendiendo" | 4,0:1 |
| `--color-motor-apagado` | `#7A7069` | Punto "apagado" | 4,8:1 |
| `--color-deshabilitado-texto` / `-fondo` | `#6E655E` / `#ECE6DE` | Botón deshabilitado | 4,6:1 (se mantiene legible) |
| Barra de nivel | `#4F3CC9`; estimada `#2E1F8F` | Gráfico A1–C2 | 7,4:1 y 12,3:1 sobre blanco |

### Modo oscuro
| Token | Valor | Contraste |
|---|---|---|
| `--color-fondo` / `--color-superficie` | `#15121A` / `#211C29` | — |
| `--color-texto` | `#F4EFE9` | 16,2:1 sobre fondo; 14,6:1 sobre superficie |
| `--color-texto-suave` | `#BDB3AA` | 8,1:1 sobre superficie; 7,2:1 sobre superficie suave |
| `--color-borde-control` | `#8E8598` | 4,7:1 |
| `--color-primario` | `#A99BFF` | 7,0:1 sobre superficie; 7,8:1 sobre fondo |
| `--color-sobre-primario` | `#17112E` | 7,6:1 sobre primario (hover `#C2B8FF`: 10,0:1) |
| `--color-acento` / `-texto` | `#FF8E63` | 7,4:1 |
| Éxito / error / aviso / info | `#7EE0A6`·`#12301F` / `#FFA59C`·`#3A1714` / `#F7C873`·`#352608` / `#C9C0FF`·`#261F45` | 8,9 / 8,5 / 9,4 / 9,1:1 |
| Motor listo / encendiendo / apagado | `#4FCB85` / `#F2A93B` / `#9C929F` | 8,1 / 8,3 / 5,6:1 |
| Deshabilitado | `#9A919F` sobre `#2B2534` | 4,9:1 |
| Barra de nivel | `#A99BFF`; estimada `#D7D0FF` | 7,0:1 y 11,4:1 |

Reglas de color:
- **Nunca solo color.** Estado del motor = punto + palabra; ejercicio = icono + "Correcta/Incorrecta";
  nivel estimado = barra más oscura + etiqueta "Estimado" + negrita.
- **El acento mandarina no lleva texto pequeño en claro** (3,5:1): se usa para el anillo del nivel, el
  punto del logotipo y destellos de logro. Para texto, `--color-acento-texto`.
- **Gráfico de niveles = una sola escala (violeta)**, ordinal A1→C2, sin arcoíris por nivel.

### Modo oscuro: por qué
La demo se proyecta ante el jurado y se usa en móviles de noche; el modo oscuro automático lo pidió el
usuario. Se activa con `prefers-color-scheme` vía `color-scheme: light dark` + `light-dark()`. No hay
selector de tema en la app (no hace falta y evita guardar preferencias en el navegador); las maquetas
traen un selector solo para revisar ambos modos.

## 3. Tipografía
- **Sin fuentes web**: pilas del sistema (cero descargas, cero CDNs, nada que filtre datos).
  - Títulos: `ui-rounded` (SF Pro Rounded en Apple) → Segoe UI Variable Display (Windows) → system-ui.
    Peso 750, interlineado 1,2, ligero tracking negativo (−0,01 em).
  - Texto: Segoe UI Variable Text / system-ui. Cuerpo 16 px, interlineado 1,55.
  - Cifras (nivel, %, tiempos): `font-variant-numeric: tabular-nums` para que no "bailen".
  - Textos del usuario y enunciados de ejercicios en inglés: misma fuente, `lang` correcto.
- Escala: 12 / 14 / 16 / 18 / 22 / 26–34 (h1, fluida) / 56–80 (cifra del nivel, fluida).
- Etiquetas de sección pequeñas en MAYÚSCULAS 12 px, peso 700, tracking 0,06 em, color texto suave.
- Opción si el usuario quiere más personalidad: **una** fuente libre autoalojada (p. ej. Nunito, OFL)
  solo para títulos, servida desde `web/public/fuentes/` con `font-display: swap`. No incluida en v1.

## 4. Espaciado, rejilla y radios
- Escala base 4 px: 4, 8, 12, 16, 24, 32, 48, 64 (`--espacio-1` … `--espacio-8`).
- Contenido máx. 1152 px; columnas de lectura máx. 672 px.
- Móvil (360 px): márgenes 16 px, una columna, barra de navegación inferior de 64 px + área segura.
- Escritorio (≥ 1024 px): dos columnas 5/7 en Analizar texto y voz (entrada | resultado pegajoso).
- Radios: 8 (chips pequeños), 12 (campos, botones), 20 (tarjetas), 28 (tarjeta protagonista), píldora.

## 5. Sombras y profundidad
Tres niveles cálidos (tinte marrón, no negro): `--sombra-1` (campos), `--sombra-2` (tarjetas),
`--sombra-3` (tarjeta de resultado, diálogo). Botón primario con halo del propio color
(`--sombra-primario`). En oscuro la profundidad la dan sobre todo las superficies más claras.

## 6. Movimiento
- Duraciones: 120 ms (hover, presión), 220 ms (aparecer/ocultar), 420 ms (barras, anillo de nivel).
- Microanimaciones previstas: botón que se hunde 1 px al pulsar; barras de probabilidad que crecen
  desde 0; anillo del nivel que se dibuja; check de "Correcta" con pequeño rebote; pulso suave del
  punto "encendiendo"; brillo que recorre los esqueletos; ondas del micrófono al grabar.
- `prefers-reduced-motion: reduce`: duraciones a 0, sin pulso ni brillo (el esqueleto queda estático y
  el progreso sigue siendo legible por texto).
- Nada parpadea más de 3 veces por segundo.

## 7. Iconografía
- SVG inline propios, trazo 2 px, extremos redondeados, rejilla 24×24, `currentColor` (estilo
  compatible con Lucide, licencia ISC/MIT, si frontend-ui prefiere instalar `lucide-react` por npm).
- Lista mínima: casa, texto (documento), micrófono, subir, diana (practicar), info, escudo (aviso),
  rayo (motor), check, cruz, alerta, reloj, globo (idioma), chispa (ejemplo), salir, papelera, reproducir.
- Decorativos con `aria-hidden="true"`; si un icono es el único contenido de un botón, `aria-label`.
- Logotipo: palabra "gapwise" en minúsculas (fuente de títulos, 750) con un **puente**: dos bloques
  redondeados separados por un hueco y un arco mandarina que los une ("cerrar la brecha"). Es SVG propio.

## 8. Accesibilidad (WCAG 2.2 AA)
- Foco visible en todo: doble anillo (`--anillo-foco`: 2 px superficie + 3 px primario).
- Objetivos táctiles ≥ 44×44 px (botones 48 px de alto; chips 40 px + margen).
- Etiquetas siempre visibles (nada de solo placeholder); errores con texto e icono, asociados con
  `aria-describedby`; regiones `aria-live="polite"` para progreso y resultados, `role="alert"` para errores.
- Gráfico de niveles: lista con valores en texto (`61,2 %`), no depende del color.
- Idioma de la página `es`; textos del usuario y enunciados con su `lang`.
- Respetar `prefers-reduced-motion` y `prefers-color-scheme`; probar con zoom 200 % y 320 px de ancho.

## 9. Voz y tono
Segunda persona del singular, frases cortas, sin jerga técnica salvo en "Acerca de" y el detalle del
modelo. Los estados de espera dicen qué pasa y cuánto puede tardar ("Encendiendo el motor de IA ·
0:42 · suele tardar 1–2 min"). Las cifras van en % con coma decimal.
