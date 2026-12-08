# Pantallas de Gapwise (v1)

Maquetas navegables: [`maqueta/index.html`](maqueta/index.html) (doble clic). Cada pantalla tiene una
barra "MAQUETA" para recorrer sus estados, cambiar claro/oscuro y simular un móvil de 360 px; se puede
enlazar un estado concreto con `#estado` (p. ej. `texto.html#sin-nivel`).

Puntos de corte: **móvil** < 640 px (una columna, barra inferior), **tableta** 640–1023 (rejillas a 2
columnas), **escritorio** ≥ 1024 (navegación superior, dos columnas en análisis). Las maquetas los
aplican con container queries sobre `.app`; en React vale igual (raíz con `container-type`) o `@media`.

Estructura común con sesión: cabecera (logo, navegación, píldora del motor, Salir) → franja del aviso
de estimación → `main` (encabezado con sobretítulo + h1 + entradilla) → barra inferior en móvil.

## 1. Código de acceso (`Codigo.tsx`) · `maqueta/codigo.html`
**Jerarquía:** marca → titular "¿Qué nivel muestra tu texto? De A1 a C2, en seis idiomas." → tres
rasgos (texto, voz, práctica) con la cinta A1–C2 decorativa → tarjeta "Entrar" (código + botón) →
sello de estimación. "Acerca de Gapwise" arriba a la derecha (sin código).
- Escritorio: dos columnas 1,1 : 0,9 (portada | formulario), centradas vertical y horizontalmente.
- Móvil: titular, rasgos y formulario apilados; el formulario queda a la vista tras el titular.
- Estados: vacío (botón deshabilitado) · escrito · comprobando (girador) · incorrecto (borde y mensaje
  de error bajo el campo, foco vuelve al campo) · demasiados intentos (429: alerta de aviso, campo y
  botón deshabilitados) · cargando sesión (logo + barra indeterminada) · sin conexión (tarjeta con
  Reintentar y Acerca de; menciona que el servidor puede tardar un minuto en despertar).

## 2. Acerca de / Para el jurado (`AcercaDe.tsx`) · `maqueta/acerca.html`
**Jerarquía:** h1 → **"Para el jurado"** (primera sección, tarjeta protagonista con degradado suave y
el **mismo texto** de `DESCRIPCION_JURADO`, 18 px) → "Qué tan fiable es" (4 cifras grandes con su IC 95
%, alerta "En uso real, las cifras bajan" con el test externo, tabla completa plegable) → "Cómo
funciona" (3 tarjetas: nivel, voz, práctica) → Privacidad y Licencias (2 tarjetas planas con checks).
- Escritorio: ancho de lectura 960 px; cifras en 4 columnas; tubería en 3.
- Móvil: cifras 2×2, todo apilado.
- Estados: con sesión (navegación normal) · público (sin navegación ni píldora; botón "Volver" en la
  cabecera y "Entrar con código" al final).
- Texto nuevo a aprobar: los tres párrafos de "Cómo funciona" (resumen de lo que ya dice la página).

## 3. Inicio (`Inicio.tsx`) · `maqueta/inicio.html`
**Jerarquía:** sobretítulo "Tu laboratorio de idiomas" + h1 "¿Qué quieres hacer hoy?" → **tarjeta del
motor** (protagonista) → 3 tarjetas de actividad (Texto, Voz, Practicar) → Privacidad + tarjeta "¿Eres
del jurado?" (lleva a Acerca de con las dos cifras clave).
- Escritorio: actividades en 3 columnas; privacidad y jurado en 2.
- Móvil: todo en una columna; la tarjeta del motor siempre primero.
- Estados del motor: comprobando (esqueleto) · apagado (botón "Encender motor de IA") · encendiendo
  (cronómetro, barra estimada sobre 120 s, 3 pasos, "puedes seguir usando la app") · listo (idiomas
  con nivel, "Comprobado hace N s") · no disponible (`puede_encender=false`) · error de salud.
  Con el motor no listo, cada actividad muestra la etiqueta "Necesita el motor" pero sigue enlazada
  (RF-13: se puede preparar el texto o elegir temas).

## 4. Analizar texto (`AnalizarTexto.tsx`) · `maqueta/texto.html`
**Jerarquía:** encabezado → [entrada] chips de ejemplo → área de texto + contador/medidor → idioma
(segmentado, "sin nivel" marcado) → botón Analizar (+ motivo) │ [resultado] vacío/esqueleto/resultado.
- Escritorio: dos columnas 5 : 7; la del resultado es pegajosa (`top: 88px`) para ver el nivel
  mientras se edita.
- Móvil: entrada y luego resultado; al terminar, desplazar suavemente hasta el resultado y mover el
  foco a su título (h2 con `tabIndex=-1`).
- Estados:
  - **Vacío:** botón deshabilitado + "Escribe o pega un texto, o elige un ejemplo"; panel derecho con
    ilustración "Tu nivel aparecerá aquí".
  - **Texto listo:** botón activo; contador "142 palabras · El modelo lee ~380".
  - **Analizando:** botón con girador; panel con esqueleto (anillo + barras) y "suele tardar unos 5 s".
  - **Resultado:** ver componente 9 (anillo B2, vecinos, sello, escala, barras, datos, detalle,
    "Practicar a nivel B2").
  - **Con avisos:** igual, con la alerta "Toma este resultado con cautela (4 avisos)" antes del
    gráfico (ejemplo real: texto italiano de 31 palabras → aviso de texto corto, niveles sin entrenar,
    pocos datos y modelo poco seguro).
  - **Sin nivel:** inglés con el modelo actual → "No pude estimar el nivel de este texto" + el aviso
    del modelo ("Este modelo se entrenó con español, alemán, francés, portugués e italiano; no puede
    estimar el nivel de un texto en inglés.") + acción "Probar con un ejemplo en español".
  - **Error:** alerta con título por código + `mensaje` + Reintentar; el texto se conserva.
  - **Motor apagado / encendiendo:** se puede escribir y elegir ejemplo; botón deshabilitado con
    motivo y enlace "Encender ahora" (llama a `encender()` sin salir de la pantalla) o cronómetro.

## 5. Analizar voz (`AnalizarVoz.tsx`) · `maqueta/voz.html`
**Jerarquía:** encabezado → [entrada] grabador (botón 96 px, tiempo) → "o" → zona de subida → idioma
(select) + interruptor de modo mixto → botón Analizar │ [resultado] vacío / progreso / resultado.
- Escritorio: dos columnas 5 : 7 (el resultado es largo y cabe en la columna ancha).
- Móvil: grabador centrado arriba; resultado debajo con desplazamiento automático al terminar.
- Estados del grabador: inicial · pidiendo permiso · grabando (nivel de audio, tiempo, barra, botón
  rojo de parar) · permiso denegado · grabado (reproductor + Descartar / Grabar de nuevo) · archivo
  subido (píldora con nombre y tamaño).
- Estados del análisis: **en cola** (posición, cronómetro, pasos) · **procesando** (texto `progreso`
  de la API, cronómetro, "puede tardar uno o dos minutos", sello "El audio se borra en cuanto termina
  la transcripción") · **resultado** (etiqueta "Audio borrado", transcripción con muletillas
  resaltadas, 4 mosaicos de fluidez, idiomas por tiempo si hay más de uno, bloque de nivel con anillo
  + sello + probabilidades plegables, "Practicar a nivel B1") · **error** (alerta que recuerda que el
  audio enviado ya se borró y que la grabación local sigue para reintentar) · **motor apagado** (se puede
  grabar; botón Analizar deshabilitado con motivo).
- Sin habla reconocida: en lugar de la transcripción, "No se reconoció habla en el audio." con icono.
- Voz sin nivel (`voz.nivel` nulo o `nivel.nivel` nulo): mismo bloque "No pude estimar el nivel" en
  pequeño dentro del resultado; la transcripción y la fluidez se muestran igual.

## 6. Practicar (`Practicar.tsx`) · `maqueta/practicar.html`
**Jerarquía:** encabezado (incluye "no se basa en tus errores reales") → tarjeta con 3 pasos
numerados: ① Tipo (segmentado de 2) ② Temas (tarjetas-casilla + cupo) ③ Nivel (segmentado A1–C2 +
ayuda) → Generar (+ motivo) → espera → ejercicios.
- Escritorio: temas en 3 columnas; tarjetas de ejercicio a ancho completo (máx. 1152 px) con la
  respuesta y el botón en línea.
- Móvil: temas en 1 columna; campo de respuesta y botón apilados.
- Estados: sin elegir (botón deshabilitado + "Elige entre 1 y 3 temas") · 2 temas · 3 temas (resto
  deshabilitado + explicación) · genérica (paso 2 sustituido por alerta info) · motor apagado (la
  selección funciona; botón con motivo) · **generando** (configuración plegada en un resumen con
  "Cambiar", tarjeta con cronómetro, texto con los temas y el nivel, barra indeterminada, 3
  esqueletos) · **ejercicios** (marcador "2 de 4 comprobados", tarjetas en estados correcta /
  incorrecta / comprobando / pendiente, bloque final "¿Otra ronda?") · **modo desarrollo** (banda
  rayada encima de los ejercicios) · **sin ejercicios** (alerta con "Generar de nuevo" y "Probar la
  genérica") · **error** (alerta con Reintentar; la selección se conserva). "Práctica parcial"
  (`metadatos.errores` sin el aviso de desarrollo) va como alerta de aviso sobre el marcador.

## Cambios de contrato
Ninguno es obligatorio: todo el diseño usa datos que la API ya da o que se calculan en el navegador
(palabras del área de texto, nivel de audio con Web Audio, nombres MCER, marcador de ejercicios,
"comprobado hace", lista de muletillas desde `palabras[].es_muletilla`).
Mejoras opcionales, marcadas como **"requiere cambio de contrato"**:
1. `EstadoTrabajo.fase` enumerada (`transcribiendo`, `midiendo_fluidez`, `estimando_nivel`,
   `generando`, `validando`) para que la lista de pasos sea exacta en vez de mostrar `progreso` libre.
2. `EstadoServicio.arranque_estimado_s` (medido en V-02) para que la barra de encendido no use 120 s fijos.
3. `ResultadoNivel.motivo_sin_nivel` (código, p. ej. `idioma_no_soportado`) para elegir el texto y la
   acción de "Sin nivel" sin interpretar los avisos.

## Tareas para frontend-ui (priorizadas)
1. **Tokens y base**: copiar `tokens.css` a `web/src/`, reescribir `estilos.css` con la base de
   `maqueta/estilos.css` (tipografía, foco, botones, campos, tarjetas, alertas). Modo oscuro automático
   incluido.
2. **Estructura (App.tsx)**: cabecera con `Logo`, navegación en píldoras (escritorio) y barra inferior
   con iconos (móvil), píldora del motor, Salir con icono; `.franja-aviso` fija; componente `Icono` con
   los SVG de `maqueta/maqueta.js` (o `lucide-react`).
3. **Resultado de nivel**: `ResultadoNivelVista` con anillo, sello junto al nivel, avisos antes del
   gráfico, escala MCER, `BarrasProbabilidad` nueva, datos en mosaicos, detalle plegable, estado "Sin
   nivel" y acción "Practicar a nivel X" (navega con el nivel).
4. **Estado del motor**: píldora de cabecera + tarjeta de Inicio con los 6 estados, cronómetro, barra
   estimada y pasos; "Encender ahora" en los motivos de Texto/Voz/Practicar; toast al quedar listo.
5. **Analizar texto**: dos columnas, chips de ejemplo, contador de palabras con medidor, selector de
   idioma segmentado con "sin nivel", esqueleto de carga, desplazamiento y foco al resultado en móvil.
6. **Practicar**: pasos numerados, tarjetas-casilla con cupo, segmentados de tipo y nivel, resumen
   plegado, espera con esqueletos, `TarjetaEjercicio` con sellos correcta/incorrecta, marcador, banda de
   modo desarrollo (y quitar ese aviso de "Práctica parcial"), estado sin ejercicios.
7. **Analizar voz**: grabador redondo con nivel de audio (AnalyserNode), barra de tiempo, reproductor,
   zona de subida con arrastrar y soltar, interruptor de modo mixto, tarjeta de progreso con pasos,
   transcripción con muletillas resaltadas, mosaicos de fluidez, barra de idiomas por tiempo.
8. **Inicio, Código y Acerca de**: tarjetas de actividad con "Necesita el motor"; portada de Código con
   los estados de error/429/sin conexión; Acerca de con "Para el jurado" (texto idéntico), cifras con
   IC y tabla plegable.
9. **Movimiento y pulido**: animaciones de barras, anillo, sellos y botones; comprobar
   `prefers-reduced-motion`, zoom 200 %, 320 px, teclado y lector de pantalla; actualizar pruebas de
   Vitest que dependan de textos o roles cambiados (p. ej. "Correcta" → "¡Correcta!").
