# Requisitos de la app web de Gapwise

**Estado: aprobado (2026-12-07)**
Revisión 1 (2026-12-07): motor en Modal en vez de Kaggle.

Decisiones confirmadas por el usuario en las rondas 3 y 4 ("acepto las recomendadas") y en la revisión 1
("Modal (Recomendado)"). Las que provienen de una recomendación del analista aceptada en bloque se marcan
"(recomendación aceptada por el usuario en bloque)".

## 1. Visión
Una demo académica para el jurado del curso, que se entrega en 1–2 semanas. Es una app web en Render, protegida
con código de acceso, que muestra las tres piezas de Gapwise: estimar el nivel MCER de un texto en 6 idiomas,
transcribir voz y medir su fluidez, y practicar ejercicios de inglés generados para 1–3 debilidades que elige
el usuario. Lo pesado (clasificador, Whisper, Qwen3) corre en un "motor de IA" con GPU serverless en Modal, al
que la pasarela de Render llama por HTTPS. Es anónima, no guarda nada y dice siempre que el nivel es una
estimación del texto, no una certificación.

## 2. Personas
- **Laura, estudiante de inglés (B1).** Escribe un párrafo o habla 1–2 minutos; quiere su nivel aproximado,
  su fluidez y practicar los temas que sabe que le cuestan.
- **Jurado / evaluador del curso.** Prueba la app en vivo en varios idiomas con el código de acceso; le importa
  que funcione, qué tan fiable es y que el audio se trate con cuidado.
- **Operador (el equipo).** Despliega el motor en Modal, vigila el gasto de créditos, lo calienta antes de la
  demo y reparte el código de acceso.
- Profesor y administrador: fuera de v1.

## 3. Arquitectura funcional
Decisión original: "la idea es desplegar esto en render y que se conecte por debajo a colab o kaggle para la
gpu". Revisión 1: "Modal (Recomendado)", porque Kaggle y Colab no permiten el túnel (ver V-01).
- **Pasarela en Render** (plan gratuito): frontend + API ligera sin modelos; valida, pide el código de acceso,
  reenvía al motor y devuelve modelos de `contratos.py`.
- **Motor de IA en Modal**: endpoints web con GPU (T4) que cargan XLM-R (respaldo RoBERTa), Whisper `large-v3`
  y Qwen3; URL HTTPS estable; escala a cero cuando no hay tráfico. Pesos en un Volume de Modal, no en git.
- Python 3.12 recomendado en Render y en Modal (compatibilidad de torch y faster-whisper); en local hay 3.15.2
  con las dependencias base verificadas con `pip --dry-run`.
- Recorridos: **Código de acceso** → **Inicio** (avisos y estado del motor) → **Analizar texto** →
  **Analizar voz** → **Practicar** (elegir 1–3 debilidades y nivel → ejercicios → calificación) →
  **Acerca de** (cifras, límites, privacidad, licencias).

Idiomas (confirmado: "Analiza 6, practica inglés (Recomendado)"): análisis en en, es, de, fr, pt, it;
práctica solo en inglés. Interfaz solo en español. Sin cuentas; nada se persiste.

## 4. Requisitos funcionales

| ID | Descripción | MoSCoW | Módulo |
|---|---|---|---|
| RF-01 | Estimar el nivel MCER de un texto escrito (en el motor) | Must | `demo.procesar`, `nivel/clasificar.clasificar_multilingue`, `formatear` |
| RF-02 | Detectar el idioma del texto o aceptar uno elegido | Must | `idiomas.py`, `clasificar_multilingue` |
| RF-03 | Analizar audio: transcripción, idioma, fluidez (en el motor) | Must | `voz/transcribir.analizar_audio`, `voz/fluidez.py` |
| RF-04 | Borrar el audio en Render y en el motor tras transcribirlo; nunca persistirlo | Must | `analizar_audio(borrar_audio=True)` + nuevo |
| RF-05 | Aviso "estimación del texto, no certificación" junto a todo nivel | Must | nuevo (UI) |
| RF-06 | Elegir 1–3 debilidades de la lista y un nivel → `PerfilDebilidades` con `fuente="manual"` | Must | `contratos.PerfilDebilidades`, `debilidades/categorias.py` + nuevo |
| RF-07 | Generar la práctica personalizada para ese perfil con Qwen3 en el motor | Must | `ejercicios/generador.Generador.generar(perfil, modo="personalizado")`, `llm.QwenLocal` |
| RF-08 | Calificar cada respuesta con explicación en español | Must | `ejercicios/calificar.calificar` → `Resultado` |
| RF-09 | Clasificador XLM-R con RoBERTa de respaldo solo inglés y aviso | Must | `nivel/` (confirmado: "XLM-R, con RoBERTa de respaldo (Recomendado)") |
| RF-10 | URL del motor (Modal) configurada por variable de entorno en Render | Must | nuevo (`web/pasarela/`) |
| RF-11 | Autenticación pasarela→motor con secreto compartido en cabecera HTTPS | Must | nuevo (`web/comun/`, `entorno.py`) |
| RF-12 | Chequeo de salud del motor y estado visible en la UI | Must | nuevo |
| RF-13 | Modo degradado con el motor apagado, con timeouts y mensajes claros | Must | nuevo |
| RF-14 | Mostrar los avisos del sistema (texto corto, idioma no soportado, respaldo solo inglés) | Must | `procesar()["avisos"]` + nuevo (UI) |
| RF-15 | Código de acceso para el jurado y el equipo | Must | nuevo |
| RF-16 | Práctica genérica por nivel como respaldo | Should | `Generador.generar(perfil, modo="generico")` |
| RF-17 | Textos de ejemplo cargables con un clic (propios, no de FCE) | Should | nuevo |
| RF-18 | Modo mixto de idiomas en el audio | Should | `analizar_audio(modo_mixto=True)` |
| RF-19 | Página "Acerca de" con cifras de validez, privacidad y licencias | Should | nuevo |
| RF-20 | Banco de prácticas pregeneradas servido desde Render con el motor apagado (recomendación aceptada por el usuario en bloque) | Could | `contratos.Practica` + nuevo |
| RF-21 | Diagnóstico de debilidades desde texto libre | Won't (v1) | no existe (pendiente: LLM + ERRANT) |
| RF-22 | Cuentas, historial y panel del profesor | Won't (v1) | — |

### Criterios de aceptación (Dado / Cuando / Entonces)
- **RF-01** Dado un texto de 50 palabras o más en uno de los 6 idiomas y el motor listo, cuando pulso
  "Analizar", entonces veo un nivel A1–C2 y la probabilidad de cada nivel en %.
- **RF-02** Dado un texto en francés con "Detectar", entonces el idioma mostrado es "francés"; dado un idioma
  no soportado, entonces veo un aviso y ningún nivel.
- **RF-03** Dado un audio de 1 min en español, entonces veo transcripción, idioma, palabras por minuto, pausas
  de más de 0,5 s, muletillas y nivel.
- **RF-04** Dado cualquier análisis de audio, terminado con éxito, con error o por timeout, entonces el archivo
  no existe en Render ni en el contenedor de Modal (prueba automática en ambos lados), no se escribe en el
  Volume, ninguna API acepta un parámetro para conservarlo y el audio no aparece en logs.
- **RF-05** Dada cualquier pantalla con un nivel, entonces el aviso es visible sin hacer scroll.
- **RF-06** Dada la lista de las 9 categorías con su etiqueta en español, cuando elijo 1–3, entonces se crea
  un perfil válido según `contratos.py` con `fuente="manual"`, `evidencias=[]` y `nivel_estimado` igual al
  del texto analizado antes en la sesión o, si no hay, al que elijo; con 0 o 4 categorías el botón está
  deshabilitado. Ortografía y puntuación se muestran desaconsejadas (`EXCLUIDAS_POR_DEFECTO`).
- **RF-07** Dado un perfil con "preposiciones" y "tiempos verbales", entonces recibo una `Practica` con
  `modo="personalizado"` y todos sus ejercicios tienen `debilidad` en esas categorías.
- **RF-08** Dada una respuesta de `respuestas_validas` con otras mayúsculas o espacios, entonces se marca correcta.
- **RF-09** Dado que XLM-R no está cargado y analizo un texto en alemán, entonces veo un aviso de que solo
  se soporta inglés y ningún nivel inventado.
- **RF-10** Dada la variable de entorno con la URL HTTPS de Modal en Render, cuando la pasarela arranca,
  entonces todas las llamadas al motor usan esa URL; si falta o no es HTTPS, la pasarela arranca en modo
  degradado y lo indica en el estado. La URL no está en el repo.
- **RF-11** Dada una petición al motor sin la cabecera del secreto o con un valor incorrecto, entonces el motor
  responde 401 y no procesa nada; la comparación es en tiempo constante (`hmac.compare_digest`). El secreto
  vive en un Modal Secret y en una variable de entorno de Render; no aparece en el frontend, el repo ni logs.
- **RF-12** Dado el motor apagado (escalado a cero), arrancando (arranque en frío, estimado 1–2 min sin medir)
  o listo, entonces la UI muestra "Motor de IA apagado", "arrancando" o "listo" y se actualiza en 30 s o
  menos; el primer análisis tras un apagado muestra que el motor está arrancando en vez de un error.
- **RF-13** Dado el motor apagado o arrancando, entonces la UI, los avisos, la página "Acerca de" y la selección
  de debilidades siguen funcionando, y los botones de análisis y práctica muestran el motivo en lugar de
  fallar; dado un motor que no responde, entonces la pasarela corta por timeout (texto 15 s, audio 120 s,
  práctica 180 s, más el arranque en frío; valores provisionales hasta V-02 y V-05) y muestra un mensaje en español.
- **RF-15** Dado un visitante sin código válido, cuando llama a cualquier endpoint de Render que use el motor
  (texto, voz, práctica, calificación), entonces recibe 401 y no se reenvía nada al motor; dado el código
  correcto, entonces accede durante la sesión del navegador. El código se configura por variable de entorno
  en Render, no está en el repo ni en el frontend compilado, y cambiarlo invalida las sesiones anteriores.

## 5. Requisitos no funcionales
- **RNF-01 Rendimiento** (motor listo en la T4 de Modal; metas por medir en V-02): texto 5 s o menos; audio de
  1 min con Whisper `large-v3`, 30 s o menos; práctica personalizada, 90 s o menos con progreso visible;
  calificación 1 s o menos. Sin contar el arranque en frío. Un solo envío a la vez por usuario.
- **RNF-02 Despliegue**: pasarela (frontend + API) en Render Free sin modelos; motor en Modal con GPU T4; pesos
  en un Volume de Modal (`ruta_datos()`/`ruta_cache()` apuntan ahí), nunca en git. Python 3.12 en ambos.
- **RNF-03 Seguridad del canal**: solo HTTPS (Render y Modal lo dan); secreto compartido y código de acceso en
  variables de entorno de Render y en Modal Secrets, nunca en el código; CORS limitado al dominio del frontend.
- **RNF-04 Privacidad**: texto y audio solo en memoria o en archivos temporales que se borran; ni Render ni
  Modal los registran en logs ni los guardan en el Volume; aviso de que se procesan en servidores de terceros
  (Render y Modal); sin analítica de terceros.
- **RNF-05 Licencias**: ni datos de FCE ni pesos ni un banco con frases de FCE entran al repo; uso no
  comercial y acceso restringido (RF-15); Whisper de OpenAI (MIT), no CrisperWhisper (recomendación aceptada
  por el usuario en bloque).
- **RNF-06 Concurrencia**: 1–5 usuarios a la vez; como máximo 1 contenedor de GPU, que procesa en cola, y la
  UI muestra la espera.
- **RNF-07 Costo**: límite de gasto configurado en Modal dentro del crédito mensual; contenedor caliente
  (mínimo 1) solo durante la demo; el resto del tiempo, escala a cero.
- **RNF-08 Accesibilidad**: WCAG 2.1 AA básico (contraste, foco visible, etiquetas, uso con teclado).
- **RNF-09 Móvil**: usable desde 360 px de ancho; grabar audio desde el navegador del móvil (HTTPS).
- **RNF-10 Contrato**: respuestas = modelos de `contratos.py`, sin romperlos; pasarela y motor comparten el mismo.
- **RNF-11 Idioma y formato**: textos al usuario en español; cifras en % con coma decimal.

## 6. Fuera de alcance (v1)
Cuentas y login; historial o progreso guardado; panel del profesor y administrador; diagnóstico de
debilidades desde texto libre; práctica en idiomas distintos del inglés; interfaz en otros idiomas;
certificación de nivel; uso comercial; acceso abierto sin código; motor con GPU siempre encendido (24/7);
Kaggle o Colab como motor en producción.

## 7. Supuestos y riesgos
- **Render Free** (verificado en render.com/docs/free, 2026-12-07): 512 MB de RAM, 0,1 CPU, se suspende tras
  15 min sin tráfico y tarda ~1 min en despertar, 750 h/mes, sin disco persistente, puede reiniciarse en
  cualquier momento y Render dice "Do not use them for production". Aceptable para una demo; los modelos no
  caben: todo lo pesado va a Modal. Despertar la pasarela antes de la presentación.
- **Créditos de Modal**: plan Starter con $30/mes de crédito y T4 ~$0,59/h según lo informado, sin verificar
  (V-05). Riesgo de agotarlos con un contenedor caliente olvidado o con abuso; mitigación: límite de gasto,
  alerta, código de acceso y calentar solo durante la demo.
- **Arranque en frío del motor**: cargar XLM-R, Whisper `large-v3` y Qwen3 en la T4 puede tardar 1–2 min
  (estimado, sin medir). Sumado a la pasarela dormida, el primer uso puede tardar varios minutos.
- **Memoria de la T4 (16 GB)**: Qwen3-8B + Whisper `large-v3` + XLM-R a la vez puede no caber sin cuantizar;
  confirmarlo en V-02.
- **Pesos fuera del repo**: se suben a un Volume de Modal, no a git (FCE es no comercial).
- **Datos del usuario en terceros**: texto y audio viajan a Render y Modal. HTTPS, aviso de privacidad
  explícito y borrado en ambos lados.
- **Despliegue público y FCE**: un modelo entrenado con FCE queda accesible por internet; mitigación: código
  de acceso (RF-15) y uso solo académico.
- **XLM-R sin entrenar**: hoy solo `roberta-base` (inglés) está entrenado; si XLM-R no se entrena a tiempo,
  solo funciona el análisis en inglés (RF-09).
- **Expectativas de precisión**: QWK 84,9 en test, pero 57,4 (41,0 % de exactitud; 89,1 % a ±1 nivel) en
  ICLE, lo más parecido al uso real. La UI y "Acerca de" deben decirlo.
- **Qwen3 sin corrida en GPU**: no hay resultados medidos de calidad ni de tiempo; los 90 s de RNF-01 son una meta.
- **Perfil manual sin evidencias**: es práctica por tema elegido, no por errores detectados; la UI no debe
  presentarla como diagnóstico.
- **Plazo** de 1–2 semanas: justo para pasarela + motor en Modal + frontend + pruebas; RF Could y Should se
  recortan primero.

## 8. Verificaciones
No quedan decisiones pendientes.
- **V-01 (cerrada, negativa)**: túnel desde Kaggle o Colab. En un hilo de soporte de Kaggle, un miembro del
  staff dice que el tunneling está "generally blocked" (https://www.kaggle.com/product-feedback/563830) y hay
  usuarios que reportan filtros de abuso; la FAQ de Colab prohíbe en el plan gratuito "connecting to remote
  proxies" y usar el notebook principalmente vía web UI (https://research.google.com/colaboratory/faq.html).
  No se pudieron leer los ToS oficiales de Kaggle (cargan por JS). Resultado: motor en Modal (revisión 1).
- **V-02 (pendiente)**: medir en la GPU de Modal el arranque en frío y los tiempos de texto, audio de 1 min con
  `large-v3` y práctica con Qwen3, y la memoria usada; ajustar RNF-01 y los timeouts de RF-13.
- **V-03 (cerrada, verificada)**: límites de Render Free, ver sección 7.
- **V-04 (pendiente)**: confirmar que XLM-R queda entrenado y medir su QWK por idioma antes de la demo.
- **V-05 (pendiente)**: confirmar en modal.com/pricing el crédito del plan Starter y el precio de la T4, y el
  timeout máximo de las peticiones HTTP de los endpoints web de Modal (afecta a la práctica con Qwen3).
