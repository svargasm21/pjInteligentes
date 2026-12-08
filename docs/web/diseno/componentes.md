# Componentes de Gapwise (v1)

Clases y valores de referencia en [`maqueta/estilos.css`](maqueta/estilos.css) y [`tokens.css`](tokens.css).
Componente React actual entre paréntesis (en `web/src/componentes/`); "nuevo" si no existe.
Regla común: todo estado se comunica con **texto + icono/forma**, nunca solo con color; foco visible con
`--anillo-foco`; objetivos táctiles ≥ 44 px.

## 1. Botones (`.boton`)
| Variante | Uso | Notas |
|---|---|---|
| Primario | Una acción principal por zona: Analizar, Generar, Entrar, Encender | Fondo `--color-primario`, halo `--sombra-primario`, 48 px de alto, radio 12 |
| Secundario (`.boton-secundario`) | Reintentar, Cambiar temas, Analizar otro | Borde `--color-borde-control`, texto primario |
| Fantasma (`.boton-fantasma`) | Salir, Descartar, Cambiar | Sin borde; hover con superficie suave |
| Pequeño (`.boton-peq`) | Dentro de alertas y resúmenes | 40 px |
| Icono (`.boton-icono`) | Salir en la cabecera, reproducir | 44×44, `aria-label` obligatorio |

Estados: hover (oscurece, 120 ms), activo (baja 1 px, sin sombra), foco (doble anillo), **cargando**
(girador 18 px + verbo en gerundio: "Analizando…", `aria-disabled="true"` para que siga siendo
enfocable y anunciable), deshabilitado (`--color-deshabilitado-*`, 4,6:1, cursor no permitido).
Un botón deshabilitado **siempre** lleva debajo su motivo (`.motivo`) enlazado con `aria-describedby`
(regla RF-13: "muestran el motivo en lugar de fallar").

## 2. Tarjetas (`.tarjeta`)
- Base: superficie, borde 1 px decorativo, radio 20, `--sombra-2`, relleno 24 (32 lateral desde 640 px).
- `.tarjeta-protagonista`: radio 28, `--sombra-3`. Para el motor en Inicio, el resultado y la espera.
- `.tarjeta-plana`: superficie suave sin sombra. Para privacidad, resúmenes y bloques secundarios.
- `.acceso` (tarjeta enlace de Inicio): burbuja de icono 48 px, título con flecha, descripción y
  etiquetas; hover sube 3 px y la flecha avanza 4 px. Con el motor no listo, etiqueta
  "Necesita el motor" (la tarjeta sigue siendo navegable).

## 3. Campos
- `.entrada` / `.area` / `.lista`: 48 px mínimo, borde 1,5 px `--color-borde-control` (4,0:1), radio 12;
  foco: borde primario + halo del 22 %. Etiqueta siempre visible encima, ayuda debajo (`.ayuda`).
- Error: borde `--color-error` + `.error-campo` (icono + texto) con `aria-invalid` y `aria-describedby`.
- Código de acceso: `.entrada-codigo` (monoespaciada, centrada, tracking amplio), `type="password"`.
- Área de texto: 220 px, redimensionable en vertical; debajo el **contador** con palabras (calculadas en
  el navegador) + "El modelo lee ~380" y un medidor fino (palabras / 380). Si hay < 50 palabras, el
  contador pasa a color aviso con "mejor 50 o más" (anticipa el aviso del modelo; no bloquea).

## 4. Selector de idioma (`SelectorIdioma`)
- Escritorio y móvil: **grupo segmentado de píldoras** (`.segmentado`, radios nativos ocultos):
  "Detectar" (con icono de globo) + los idiomas de `/api/idiomas`.
- Los idiomas que **no** están en `salud.idiomas_nivel` llevan la marca "sin nivel" (texto, no solo
  color) y una ayuda fija debajo explica qué significa. Siguen siendo elegibles (se puede transcribir
  o detectar), pero el usuario sabe que no habrá nivel.
- En Analizar voz se usa la variante `select` (`.lista`) para ahorrar altura junto al grabador; la
  opción sin nivel se etiqueta "Inglés (sin nivel)".

## 5. Chips de ejemplo (nuevo, sustituye al `select` de ejemplos)
`.chip` píldora 36 px con código de idioma (`es`, `fr`…) en mini etiqueta + título. Pulsar carga el
texto y el idioma, y limpia el resultado anterior. Grupo con `role="group"` y etiqueta "Prueba con un
ejemplo". Si hay más de 6, fila desplazable horizontal en móvil.

## 6. Chips de debilidades (`SelectorDebilidades`)
- Tarjetas-casilla `.debilidad` (1 columna en móvil, 2 desde 640, 3 desde 1024): casilla propia de
  22 px + nombre (`etiqueta_es`, con mayúscula inicial) + descripción (`descripcion_es`).
- Seleccionada: borde primario + fondo primario suave + check. Desaconsejada: etiqueta
  "Desaconsejada" (aviso) debajo; se puede elegir.
- **Cupo**: indicador de 3 segmentos + texto "2 de 3 elegidos" (`role="status"`). Con 3 elegidas, el
  resto queda deshabilitado (`disabled`, opacidad 55 %) y aparece "Ya elegiste 3. Quita uno para
  cambiarlo por otro." Con 0, el botón Generar se deshabilita con "Elige entre 1 y 3 temas".

## 7. Selector de nivel (nuevo como segmentado)
`.segmentado-bloque`: 6 celdas iguales A1…C2. Ayuda debajo: "Usamos B2, el nivel de tu último
análisis. Puedes cambiarlo." o "Elige el nivel de los ejercicios."

## 8. Selector de tipo de práctica
`.segmentado-dos`: control segmentado de 2 opciones ("Por temas elegidos" / "Genérica para mi nivel")
sobre superficie suave; la opción activa es una "tecla" blanca con sombra. En genérica, el paso
"Temas" se sustituye por una alerta info que explica que no hace falta elegir.

## 9. Resultado de nivel (`ResultadoNivelVista` + `BarrasProbabilidad`)
Orden fijo (de arriba abajo):
1. Cabecera: "Resultado" + etiqueta de idioma ("Español · detectado").
2. **Anillo de nivel** (`.anillo`, 132 px): cifra del nivel (52 px, `--color-primario-fuerte`), arco
   mandarina proporcional a la probabilidad del nivel estimado, % debajo. Al lado: "Nivel estimado: B2 ·
   Avanzado" (nombre MCER en español: A1 Acceso, A2 Plataforma, B1 Umbral, B2 Avanzado, C1 Dominio
   operativo eficaz, C2 Maestría), vecinos con su %, y el **sello de estimación** (`.aviso-sello`).
   El sello va **pegado al nivel**: cumple RF-05 sin scroll en cualquier ancho.
3. **Avisos** del resultado (si hay) en una alerta de aviso **antes** del gráfico, con el título
   "Toma este resultado con cautela (N avisos)".
4. **Escala MCER** (`.escala`): 6 celdas; estimado relleno oscuro, vecinos en primario suave.
5. **Barras de probabilidad**: lista ordinal A1→C2, una sola escala violeta; estimada más oscura, con
   contorno, valor en negrita y texto oculto "(nivel estimado)". Valores con coma decimal
   (`porcentaje()`), columna numérica tabular. Las barras crecen desde 0 en 700 ms (sin animación con
   movimiento reducido). Ancho mínimo 3 px para que el 0,4 % se vea.
6. **Datos** (`.datos`, mosaicos): Idioma (+ "detectado, confianza 99,2 %"), Palabras (+ "de ~380 que
   lee el modelo"), Modelo (`estimador`).
7. "Detalle técnico" plegable: nivel esperado (2 decimales) y vecinos.
8. Acciones: "Practicar a nivel B2" (lleva a Practicar con ese nivel) y "Analizar otro texto".

**Sin nivel** (`nivel === null`): en lugar del anillo, burbuja de aviso + "No pude estimar el nivel de
este texto" + los avisos en texto normal (no en lista de alerta: son la explicación) + frase
tranquilizadora ("preferimos no darte un nivel inventado") + escala vacía + datos + sello + acción
"Probar con un ejemplo en …" (primer ejemplo cuyo idioma esté en `idiomas_nivel`).

## 10. Indicador de estado del motor
- **Píldora** en la cabecera (todas las pantallas con sesión): punto + texto. Apagado = aro vacío
  gris; encendiendo = punto ámbar con pulso + cronómetro (`0:42`); listo = punto verde con halo. En
  móvil solo el texto corto. Es un enlace a la tarjeta del motor en Inicio.
- **Tarjeta del motor** (`EstadoMotor`, en Inicio), estados:
  - Comprobando: esqueleto + "Comprobando el estado del motor de IA…".
  - Apagado: burbuja con rayo, título, `salud.mensaje`, frase "Mientras tanto puedes…", botón
    primario "Encender motor de IA" (solo si `puede_encender`).
  - Encendiendo: título, mensaje, **cronómetro grande** (desde `encendiendo_desde_s`), barra de
    progreso **estimada** sobre 120 s (se queda en 95 % si se pasa, con el texto "Está tardando más de
    lo habitual; sigue encendiendo"), "~1:18 restante" y lista de 3 pasos (Solicitud enviada → Cargando
    los modelos → Listo). Los pasos se derivan del tiempo y del estado; no inventan fases del servidor.
  - Listo: check verde + idiomas con nivel (`idiomas_nivel`) + "Comprobado hace 12 s".
  - No disponible (`puede_encender = false`): igual que apagado, sin botón.
  - Error de salud: alerta de error con Reintentar.
- Al pasar a "listo", un toast discreto (`role="status"`) "El motor de IA está listo" si el usuario
  está en otra pantalla.

## 11. Avisos y alertas (`Alerta`, `ListaAvisos`, `AvisoEstimacion`)
| Tipo | Clase | Rol | Uso |
|---|---|---|---|
| Error | `.alerta-error` | `alert` | Fallos de red o motor; siempre con título + qué hacer + botón Reintentar si aplica |
| Aviso | `.alerta-aviso` | `status` | Avisos del modelo (`avisos[]`), práctica parcial, demasiados intentos |
| Info | `.alerta-info` | `status` | Explicaciones (práctica genérica) |
| Éxito | `.alerta-exito` | `status` | Confirmaciones breves |

- `.franja-aviso` (bajo la cabecera, todas las pantallas): el aviso completo de estimación + audio con
  icono de escudo, fondo ámbar suave, texto 14 px peso 550. Es el lugar fijo del aviso; no se puede cerrar.
- `.aviso-sello`: versión compacta junto a cada nivel y en la espera de voz ("El audio se borra en
  cuanto termina la transcripción").
- Títulos de error recomendados por código de la API: `tiempo_agotado` → "El motor tardó demasiado en
  responder"; `motor_apagado`/`motor_encendiendo` → se muestra como motivo, no como error;
  `motor_ocupado`/`trabajo_en_curso` → "Ya hay un análisis en curso"; `audio_grande` → "El audio pasa
  de 10 MB"; `audio_formato` → "No reconozco ese formato de audio"; `sin_sesion` → vuelve a Código.
  El cuerpo usa `mensaje` de la API.

## 12. Grabador de voz (`Grabador`)
- Botón redondo de 96 px (primario, halo de 10 px). Debajo, tiempo grande `0:00 / 2:00`.
- Pidiendo permiso: girador dentro del botón + "Esperando el permiso del micrófono…" + "Pulsa
  «Permitir» en el aviso del navegador".
- Grabando: botón rojo (`--color-error-borde`) con icono de parar y latido suave; **nivel de audio**
  en 14 barras verticales que se mueven con el volumen (AnalyserNode del Web Audio API, en el
  navegador, sin enviar nada); tiempo `0:37 / 2:00` y barra de tiempo; texto "Grabando… pulsa el
  botón para detener. Se detiene sola a los 2:00". Desde 1:45 la barra y el tiempo pasan a aviso.
- Grabado: reproductor propio en píldora (botón reproducir + forma de onda estática + duración) en vez
  del `<audio>` nativo; acciones "Descartar" y "Grabar de nuevo". (Se puede conservar `<audio controls>`
  oculto para accesibilidad o usarlo tal cual con estilo mínimo si el tiempo no da.)
- Permiso denegado / sin micrófono / navegador sin soporte: alerta de error con icono de candado y
  el mensaje actual.
- Alternativa: separador "o" + zona de subida (`.zona-subir`, borde discontinuo, admite arrastrar y
  soltar) con formatos y límite. Archivo elegido: píldora con nombre, tamaño y tipo.
- Modo mixto: **interruptor** (`role="switch"`) con explicación de una línea.

## 13. Progreso de trabajos (voz y práctica; `useTrabajo`)
Tarjeta protagonista con: burbuja, título de fase, texto de estado (`role="status"`), **cronómetro
grande** (`trabajo.segundos`), barra indeterminada y lista de pasos:
"Audio enviado / Solicitud enviada" → "En cola (posición N)" (`en_cola`, `posicion`) → "Procesando:
{progreso}" (`procesando`, texto libre de la API) → "Resultado". Mensaje de expectativa fijo ("Un
análisis de voz puede tardar uno o dos minutos" / "Puede tardar un par de minutos"). En práctica, tres
esqueletos de tarjeta de ejercicio debajo anticipan el resultado.

## 14. Fluidez (`FluidezVista`)
Cuatro mosaicos (`.metrica`): valor grande tabular + nombre + nota: Palabras por minuto ("mientras
hablas"), Tiempo de habla (s, "de 0:58 de audio" si hay `duracion_audio`), Pausas largas ("6,2 por
minuto · media 0,94 s · más de 0,5 s", usa `umbral_pausa_s`), Muletillas (lista de las detectadas, de
`palabras[].es_muletilla`). Sin valores de referencia "buenos/malos" (no están validados).
**Transcripción** en bloque legible 18 px con las muletillas resaltadas (`mark.muletilla`: fondo
mandarina suave + subrayado ondulado, no solo color) y leyenda. **Idiomas por tiempo** (modo mixto):
barra apilada + leyenda con % en texto.

## 15. Tarjeta de ejercicio (`TarjetaEjercicio`)
- Cabecera: "Ejercicio 1 · Completar/Corregir" + chip de la debilidad.
- Instrucción (`instruccion_es`), enunciado en bloque destacado con `lang="en"`; en "completar", el
  hueco `___` se dibuja como línea primaria (`.hueco`).
- Respuesta: campo + botón "Comprobar" a la derecha (≥ 640 px) o debajo (móvil). Enter envía.
- Estados: pendiente (botón deshabilitado hasta escribir), comprobando (girador), **correcta**
  (borde izquierdo verde 6 px, sello circular con check que rebota, "¡Correcta!" + explicación),
  **incorrecta** (borde rojo, sello con cruz, "Incorrecta" + explicación + "Respuesta esperada" en
  monoespaciada + botón "Intentar otra vez"), bloqueada por motor (motivo debajo), error (alerta).
- Marcador global (nuevo, en el navegador): "2 de 4 comprobados", barra y chips "1 correcta · 1 por
  repasar". No se guarda nada.

## 16. Banda de modo desarrollo (nuevo)
Si `practica.metadatos.modelo === "ejemplos-desarrollo"`: banda con rayado ámbar y borde discontinuo,
icono de llave, título "Modo desarrollo: ejercicios de ejemplo" y el texto del aviso. Va encima de los
ejercicios. Ese aviso se **quita** de la lista "Práctica parcial" para no repetirlo.

## 17. Esqueletos de carga
`.esqueleto`: bloques con `--color-barra-pista` y brillo que recorre (1,4 s); estáticos con movimiento
reducido. Siempre con un texto `role="status"` al lado (el esqueleto es `aria-hidden`). Se usan en:
resultado de texto, tarjeta del motor (comprobando) y ejercicios generándose.

## 18. Navegación
- Escritorio (≥ 1024): cabecera pegajosa translúcida con logotipo, navegación en píldoras
  (`aria-current="page"` = tecla blanca con texto primario), píldora del motor y Salir (icono).
- Móvil: cabecera con logotipo + píldora del motor + Salir; **barra inferior** de 5 pestañas con icono y
  etiqueta (Inicio, Texto, Voz, Practicar, Acerca); la activa lleva fondo primario suave tras el icono.
- Al cambiar de pantalla, el foco va al `main` (como hoy) y se hace scroll arriba.
- Enlace "Saltar al contenido" se mantiene.

## 19. Logotipo
SVG propio: dos bloques redondeados (primario) con un hueco y un arco mandarina que los une, + palabra
"gapwise" en minúsculas (fuente de títulos, 800). Usar como componente `Logo` con `aria-label` en el
enlace. Sirve también de favicon (solo el símbolo).
