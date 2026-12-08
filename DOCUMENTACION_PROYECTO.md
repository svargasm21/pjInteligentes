# Gapwise: documentación del proyecto

Equipo GapwiseTeam (Joan Sebastian Vargas Mosquera, Carlos Arturo Murcia Andrade, Miguel Angel Martinez Fernández).
Proyecto final del curso de Sistemas Inteligentes, Universidad Nacional de Colombia.

Este documento explica qué se construyó, por qué se tomó cada decisión, cómo se relaciona con las 11 semanas del
curso y qué preguntas puede hacer un jurado, con su respuesta. Las cifras vienen de corridas reales; donde una
cifra todavía no existe, se dice.

---

## 1. Resumen en una página

**El problema.** Un estudiante quiere saber su nivel de un idioma (A1 a C2 del Marco Común Europeo, MCER), qué le
falta para subir y practicar justo eso. Un examen da una letra sin explicación, una app da la misma ruta a todos y
un tutor cuesta por hora.

**La idea.** La persona escribe o habla un par de minutos. El sistema estima el nivel del texto, mide su fluidez
si habló, detecta sus debilidades y genera ejercicios dirigidos a ellas.

**Estado actual**

| Pieza | Estado | Dónde |
|---|---|---|
| Clasificador de nivel en inglés (`roberta-base`) | Entrenado y evaluado en Kaggle | `notebooks/clasificador_nivel.ipynb` |
| Clasificador de nivel en 6 idiomas (`xlm-roberta-base`) | Código listo y probado; falta entrenarlo en la T4 | `notebooks/gapwise_multilingue.ipynb` |
| Líneas base clásicas en 6 idiomas | Entrenadas y evaluadas (CPU) | mismo notebook |
| Voz con Whisper: idioma, palabras con tiempos, fluidez | Código listo; probado con voz sintética en español e inglés | mismo notebook |
| Generador de ejercicios con LLM (Qwen3-8B) | Código y pruebas listos; no hay resultados de una corrida en GPU | `notebooks/ejercicios_llm.ipynb` |
| Demo web (Gradio) | Código listo y probado; interfaz básica implementada en `app.py` | `src/gapwise/demo.py` |
| Diagnóstico gramatical de un texto nuevo (LLM + ERRANT) | Construido: módulo `src/gapwise/debilidades/diagnostico.py` integra LLM + ERRANT para producir `PerfilDebilidades`; pruebas con textos reales en inglés | `src/gapwise/debilidades/diagnostico.py` |
| App web final, UMAP, prueba piloto con compañeros | Parcial: `app_servicio.py` y `app.py` implementan lógica de análisis, diagnóstico, práctica y calificación; UMAP y piloto pendientes de desarrollo completo | `src/gapwise/app_servicio.py`, `src/gapwise/app.py` |

**Cifra principal (inglés, test).** El transformer logra **QWK 84,9** (intervalo del 95 %: 82,9 a 86,8),
**59,7 % de exactitud** y **96,0 % de aciertos con a lo sumo un nivel de diferencia**. Supera a la mejor línea base
de rasgos por **+7,6 puntos de QWK** (intervalo: +5,1 a +10,1), una diferencia que no se explica por el azar.

**Advertencia principal.** En textos de aprendices de otra fuente que el modelo nunca vio (ICLE), baja a QWK 57,4 y
41,0 % de exactitud. Esa es la cifra más cercana a lo que viviría un usuario real.

---

## 2. Arquitectura

```mermaid
flowchart LR
  U[Usuario] -->|escribe| T[Texto]
  U -->|habla| A[Audio]
  A --> W[Whisper<br/>idioma + palabras con tiempos]
  W --> F[Fluidez<br/>pausas, velocidad, muletillas]
  W --> T
  T --> N[Normalización del texto]
  N --> C[Clasificador de nivel<br/>XLM-R / RoBERTa]
  C --> R[Nivel + vecinos + probabilidades]
  D[Debilidades<br/>hoy: anotaciones de FCE] --> G[Generador de ejercicios<br/>Qwen3-8B 4 bits]
  R --> G
  G --> V[Verificación<br/>reglas + ERRANT + nivel]
  V -- falla --> G
  V -- pasa --> P[Práctica con clave] --> K[Calificación inmediata]
```

**Código.** Todo vive en el paquete `gapwise` (carpeta `src/gapwise/`), con 199 pruebas automáticas que corren en
CPU con modelos falsos o diminutos. Los notebooks solo clonan el repositorio, lo instalan y llaman al paquete. Así
la misma función sirve en Kaggle, en Colab, en la demo y en la futura app.

| Módulo | Qué hace |
|---|---|
| `nivel/datos.py` | Limpieza y partición sin fugas del CSV del inglés |
| `nivel/multi_datos.py` | Carga de UniversalCEFR, normalización, casi duplicados, partición multilingüe |
| `nivel/clasico.py`, `nivel/multi_clasico.py` | Líneas base clásicas |
| `nivel/transformer.py` | Ajuste fino del transformer, guardado y carga |
| `nivel/metricas.py` | Métricas en %, intervalos por remuestreo, comparación pareada |
| `nivel/clasificar.py` | Clasificar un texto propio (con idioma) |
| `idiomas.py` | Idiomas soportados, detección del idioma de un texto, muletillas por idioma |
| `voz/transcribir.py`, `voz/fluidez.py` | Whisper y medidas de fluidez |
| `ejercicios/` | LLM, prompts, generador, verificaciones, calificación |
| `debilidades/` | Categorías de error y perfiles desde FCE |
| `demo.py` | Lógica y la interfaz de la demo |

---

## 3. Datos

### 3.1 Inglés (CSV del compañero)

`dataframe_CEFR_consolidated.csv`: 8.316 textos de 6 fuentes, con 13 rasgos lingüísticos ya calculados.

| Fuente | Textos | Tipo | Palabras (mediana) |
|---|---|---|---|
| ReadMe++ | 2.822 | oraciones de lectura | 20 |
| FCE (Cambridge) | 2.469 | ensayos de aprendices, con errores anotados | 207 |
| CEFR-levelled texts (Kaggle) | 1.494 | lecturas niveladas | 354 |
| ELG | 712 | lecturas | 334 |
| ICLE | 488 | ensayos de aprendices universitarios | 650 |
| Cambridge Exams | 331 | lecturas de examen | 633 |

### 3.2 Otros idiomas (UniversalCEFR en Hugging Face)

La propuesta hablaba de 505.807 textos; lo que se puede descargar de UniversalCEFR suma unos 65.000 en 13
idiomas. De los idiomas pedidos, estos son los que hay, ya limpios:

| Idioma | Fuente | Textos útiles | Tipo | Niveles |
|---|---|---|---|---|
| Español | CAES | 5.940 (de 31.149 filas) | ensayos de aprendices | A1–C1 |
| | HablaCultura | 648 | lecturas | A2–C1 |
| | Kwiziq | 206 | lecturas | A1–C1 |
| Alemán | MERLIN | 1.033 | aprendices | A1–C1 (4 de C2) |
| | ELG | 496 | lecturas | A1–C2 |
| Francés | ReadMe++ | 1.661 | oraciones | A1–C2 |
| | Kwiziq | 344 | lecturas | A1–C1 |
| Portugués | PEAPL2 | 481 | aprendices | A1–C1 |
| Italiano | MERLIN | 806 | aprendices | A1–B1 (2 de B2) |

Quedaron fuera neerlandés, árabe, ruso, estonio, hindi, galés y checo porque no se pidieron.

**Licencias.** FCE, ICLE, CAES, MERLIN y casi todas las fuentes de UniversalCEFR son de uso no comercial
(CC BY-NC o similar). Ningún dato se sube al repositorio; se descargan al ejecutar.

### 3.3 Decisiones de limpieza (y por qué)

Cada decisión responde a un problema medido en los datos:

1. **Duplicados exactos.** En inglés había 143 textos repetidos, casi todos entre Cambridge Exams y ELG. En
   español, CAES tenía 31.149 filas pero solo 20.629 textos distintos. Se deja una copia; si las copias tienen
   niveles distintos (2 textos en inglés, 68 en los demás idiomas) se descartan todas, porque no se sabe cuál es el
   nivel correcto.
2. **Formato pre-tokenizado.** El 99,9 % de los textos de CAES y el 92 % de ICLE traían un espacio antes de cada
   signo ("hombre ! Cómo está ?"), y el 85 % de CAES unía expresiones con guion bajo ("de_antemano"). Ninguna otra
   fuente lo hacía. Sin corregirlo, el modelo puede reconocer la fuente por el formato en lugar del nivel, y un
   usuario real escribe texto normal. Se normaliza igual al entrenar y al clasificar.
3. **Casi duplicados en CAES.** CAES trae varias versiones del mismo ensayo: oraciones reordenadas, con o sin el
   primer párrafo. Se midió la similitud de cada texto de test con su vecino más cercano en train (coseno sobre
   TF-IDF). En CAES la mediana era **0,85** y el **59 %** de los textos de test tenía en train una versión con
   similitud mayor que 0,8; en las demás fuentes la mediana era 0,10–0,19. Era una fuga: el modelo reconocía el
   ensayo. Se agrupan las versiones (componentes conexas del grafo de similitud ≥ 0,8), se deja la más larga, y los
   textos parecidos (≥ 0,5) van a la misma partición. Después de la corrección: 0 % de test con similitud > 0,8 y
   mediana 0,12. El QWK del español en test bajó de 97,3 a 95,6.
4. **COPLE2 (portugués) descartado.** Etiqueta solo A, B o C, y UniversalCEFR duplicó cada uno de sus 471 textos con
   los dos niveles posibles (A1 y A2, B1 y B2, C1 y C2). No hay forma de saber el correcto.
5. **Niveles sueltos** ("B" sin número), marcadores de relleno ("none", 214 veces en CAES) y textos de menos de 3
   palabras: fuera.
6. **Equilibrio.** CAES solo sería más de la mitad de todos los datos. Se limita a 1.500 textos por nivel, para que
   el modelo no aprenda casi solo español.
7. **Nivel de FCE.** Se mantiene el mapeo de bandas del compañero (banda 3 → B1, etc.) para ser consistentes con el
   CSV. Es discutible: FCE es un examen B2 y la banda 3 es el aprobado. Está documentado como limitación.

### 3.4 Partición sin fugas

Reglas (semana 4):

- **FCE por candidato.** Cada candidato escribió 2 respuestas. Con una partición al azar por texto, una respuesta
  podía quedar en train y la otra en test, y el modelo reconocería a la persona. Se usa la partición oficial de FCE,
  hecha por candidato.
- **Test externo.** Una fuente completa queda fuera del entrenamiento: ICLE (inglés), HablaCultura (español) y ELG
  (alemán). Mide si el modelo generaliza a una fuente que nunca vio. Francés, portugués e italiano no tienen una
  segunda fuente de tamaño suficiente.
- **El resto, 70/15/15 por grupo**, estratificado por fuente y nivel: cada fuente y cada nivel aparecen en las tres
  particiones en la misma proporción.
- **Verificación automática:** el código comprueba que ningún texto ni ningún grupo aparezca en dos particiones.

| | Inglés | 6 idiomas |
|---|---|---|
| Train | 5.762 (70,5 %) | 13.070 (66,1 %) |
| Validation | 942 (11,5 %) | 2.507 (12,7 %) |
| Test | 977 (12,0 %) | 2.575 (13,0 %) |
| Test externo | 488 (6,0 %) | 1.632 (8,2 %) |

Validation y test pesan menos del 15 % porque la partición oficial de FCE deja pocos textos en dev (159) y test
(194), y porque las fuentes externas no se reparten.

---

## 4. Modelos

### 4.1 Por qué estos modelos

La propuesta pide comparar contra líneas base antes de afirmar que un modelo grande aporta algo. Se construyó una
escalera, de lo más simple a lo más complejo:

| Modelo | Entrada | Para qué está |
|---|---|---|
| Mayoritaria | nada | Piso: predecir siempre el nivel más frecuente |
| KNN | rasgos | Vecinos más cercanos (semana 5) |
| Naïve Bayes | n-gramas de caracteres | Modelo probabilístico simple (semana 5) |
| Regresión logística sobre rasgos | rasgos | **La línea base que pide la propuesta** |
| Gradient boosting sobre rasgos | rasgos | Árboles en ensamble: relaciones no lineales |
| Regresión logística sobre TF-IDF | palabras o caracteres | Cuánto dice el vocabulario solo |
| Híbrido (solo inglés) | TF-IDF + rasgos | Lo mejor del notebook original |
| Transformer | texto | El modelo propuesto |

**Rasgos.** En inglés, los 13 del compañero: diversidad léxica (MATTR), nivel medio de las palabras según listas
MCER, frecuencia de las palabras, concreción, densidad léxica, largo de oraciones, altura del árbol sintáctico,
distancia de dependencias, entropía de categorías gramaticales, sufijos, dos índices de legibilidad y largo del
texto. Varios dependen del inglés (listas de vocabulario, spaCy en inglés), así que para 6 idiomas se usan 8 rasgos
que sirven en cualquiera: largo del texto, de las palabras y de las oraciones, proporción de palabras largas,
diversidad léxica, comas y signos por palabra, mayúsculas, y el idioma como variable.

**N-gramas de caracteres** (pedazos de 2 a 4 letras): funcionan en cualquier idioma sin tokenizador y capturan
terminaciones verbales y ortografía.

### 4.2 El transformer

- **Inglés:** `roberta-base` (125 M parámetros, 12 capas). **6 idiomas:** `xlm-roberta-base` (278 M parámetros,
  misma arquitectura, preentrenado con 100 idiomas; 192 M de sus parámetros están en los embeddings de un
  vocabulario de 250.000 piezas).
- **Ajuste fino parcial.** Se congelan los embeddings y las 6 primeras de 12 capas; se entrenan las 6 superiores y
  la cabeza de clasificación (unos 43 M de parámetros). La propuesta lo pedía ("ajustamos la última capa y parte de
  las demás"). Las capas bajas guardan conocimiento general del idioma que no conviene alterar con pocos datos; las
  altas se adaptan a la tarea. Además entrena más rápido.
- **Pérdida:** entropía cruzada con pesos por clase (inversa de la raíz de la frecuencia), para que A1 y C2, con
  pocos textos, no queden ignorados.
- **Regularización:** weight decay 0,01, dropout del modelo, warmup + decaimiento lineal de la tasa de aprendizaje,
  recorte de gradiente y early stopping con paciencia 2 sobre el QWK de validation.
- **Eficiencia:** precisión mixta float16 (la T4 no tiene bfloat16), lotes agrupados por longitud (muchas oraciones
  cortas: menos relleno) y máximo 512 tokens.
- **Selección:** se queda la época con mejor QWK en validation. Test se mide una sola vez.

**Entrenamiento real del inglés** (Kaggle, T4): 45 s por época, 227 s en total.

| Época | Pérdida train | Pérdida validation | Exactitud validation | QWK validation |
|---|---|---|---|---|
| 1 | 1,536 | 1,087 | 51,7 | 80,8 |
| 2 | 1,066 | 1,151 | 50,8 | 78,5 |
| **3** | 0,923 | **0,981** | **60,6** | **84,7** |
| 4 | 0,779 | 1,091 | 58,4 | 83,1 |
| 5 | 0,643 | 1,204 | 57,0 | 83,4 |

Desde la época 3 la pérdida de train sigue bajando y la de validation sube: el modelo empieza a memorizar. El early
stopping paró en la 5 y conservó la 3.

---

## 5. Métricas: cuáles y por qué

| Métrica | Qué mide | Por qué se usa |
|---|---|---|
| **QWK** (kappa cuadrático ponderado) | Acuerdo entre nivel real y predicho, descontando el azar; el error pesa según el cuadrado de la distancia | **Métrica principal.** Los niveles están ordenados: decir C1 a alguien de A2 es mucho peor que decirle B1. Con pesos cuadráticos, errar por 2 niveles cuesta 4 veces más que por 1 |
| Exactitud | % con el nivel exacto | Fácil de entender, pero trata igual errar por 1 que por 5 |
| Exactitud ±1 | % con el nivel exacto o el vecino | La frontera entre niveles contiguos es borrosa; la propuesta muestra el nivel y sus vecinos |
| F1 macro | Promedio del F1 de cada nivel, sin ponderar | Las clases están desbalanceadas (A1 y C2 tienen pocos textos); un modelo que ignora los extremos saca buena exactitud pero mal F1 macro |

**Cómo se lee el QWK.** 0 es acuerdo por azar (la línea base mayoritaria da exactamente 0) y 100 es acuerdo
perfecto. Se reporta multiplicado por 100 para leerlo junto a los porcentajes.

**Intervalos de confianza por remuestreo (bootstrap).** Se toman 1.000 muestras con reemplazo de los textos de test
y se recalcula la métrica en cada una; el intervalo del 95 % va del percentil 2,5 al 97,5. Dice cuánto podría
cambiar la cifra con otro test del mismo tamaño.

**Comparación pareada.** Para saber si un modelo le gana a otro, se remuestrean los mismos textos para los dos y se
mira la diferencia. Si el intervalo de la diferencia no incluye 0, la mejora no se explica por el azar del test.

**Validación cruzada por grupos** (5 pliegues, sin separar a un mismo candidato) para medir cuánto varía la métrica
entre particiones. La selección final se hace con validation, no con validación cruzada, porque el transformer
tarda demasiado para entrenarlo 5 veces.

---

## 6. Resultados

### 6.1 Inglés (Kaggle, T4)

Todo en %, el QWK ×100. Los hiperparámetros y el modelo final se eligieron por QWK en validation.

| Modelo | Exactitud Train / Val / Test / ICLE | QWK Train / Val / Test / ICLE |
|---|---|---|
| Mayoritaria | 27,3 / 23,4 / 23,6 / 23,4 | 0 / 0 / 0 / 0 |
| Rasgos + regresión logística | 41,3 / 39,6 / 40,7 / 20,5 | 68,0 / 73,9 / 73,3 / 15,3 |
| Rasgos + gradient boosting | 98,2 / 51,5 / 55,5 / 37,3 | 99,3 / 77,1 / 77,3 / 23,1 |
| TF-IDF + regresión logística | 99,4 / 45,4 / 42,5 / 26,2 | 99,7 / 69,1 / 69,1 / 21,9 |
| Híbrido TF-IDF + rasgos | 98,1 / 47,2 / 50,8 / 28,3 | 98,2 / 76,5 / 78,5 / 23,4 |
| **Transformer (roberta-base)** | 71,3 / 60,6 / **59,7** / 41,0 | 89,3 / 84,7 / **84,9** / 57,4 |

- **El transformer supera a la línea base de rasgos** por +7,6 de QWK en test (IC 95 %: +5,1 a +10,1).
- **Los modelos clásicos memorizan:** 98–99 % en train contra 42–55 % en test. El transformer no (71 % contra 60 %).
- **El test externo es el punto débil:** QWK 57,4. Aun así, es más del doble que los rasgos (23,1).

### 6.2 Seis idiomas, líneas base (CPU local)

| Modelo | Exactitud Train / Val / Test / Externo | QWK Train / Val / Test / Externo |
|---|---|---|
| Mayoritaria | 28,4 / 26,8 / 26,8 / 27,1 | 0 / 0 / 0 / 0 |
| Naïve Bayes (caracteres) | 51,4 / 45,7 / 43,6 / 16,4 | 46,1 / 46,9 / 42,4 / 19,3 |
| Rasgos + regresión logística | 40,3 / 39,4 / 39,7 / 22,2 | 64,7 / 64,4 / 66,9 / 29,0 |
| Rasgos + KNN (k = 15) | 99,8 / 50,9 / 51,9 / 29,8 | 99,9 / 70,5 / 72,3 / 31,7 |
| Rasgos + gradient boosting | 59,9 / 50,0 / 50,7 / 23,7 | 76,7 / 69,6 / 73,2 / 32,0 |
| **Caracteres + regresión logística** | 92,8 / 64,3 / **65,6** / 25,9 | 95,7 / 79,8 / **82,1** / 31,5 |

Validación cruzada de 5 pliegues por grupos sobre train: rasgos + KNN (la mejor línea base de rasgos en
validation, la que usa el notebook) da QWK 68,4 ± 0,5; rasgos + regresión logística, 64,5 ± 1,1. La variación entre
pliegues es pequeña, así que la partición no está favoreciendo a un modelo por suerte.

**Por idioma (caracteres + regresión logística, QWK en test):** español 95,6 · alemán 83,4 · portugués 73,5 ·
inglés 71,8 · italiano 67,8 · francés 67,1.

**Cuidado con el español.** 92 % de exactitud en test es demasiado bueno para creerlo como medida del nivel. Aun
después de quitar los casi duplicados, el texto de train más parecido a cada texto de test de CAES tiene el mismo
nivel el 90,8 % de las veces (en las otras fuentes, 26–62 %). La explicación más probable es que en CAES cada nivel
respondió a consignas distintas, y el modelo reconoce el tema de la consigna. El test externo lo confirma: en
HablaCultura (lecturas en español que no se vieron) el QWK cae a 16,5.

**Test externo por idioma:** alemán 31,1 · inglés 21,3 · español 16,5. Las tres fuentes externas son de otro tipo
que las de entrenamiento (en español y alemán, lecturas frente a ensayos de aprendices), así que mide cuánto se
sostiene el modelo cuando cambia la fuente.

### 6.3 Seis idiomas, transformer

**Pendiente:** se obtiene al correr `gapwise_multilingue.ipynb` en Kaggle. El notebook imprime las mismas tablas,
el QWK por idioma, la comparación contra la mejor línea base de rasgos y los intervalos.

---

## 7. Voz con Whisper

**Qué es Whisper.** Un modelo de reconocimiento de voz de OpenAI, entrenado con unas 680.000 horas de audio. Es un
transformer codificador-decodificador: el codificador recibe el espectrograma (la energía del audio por frecuencia
y tiempo), pasa por dos capas convolucionales y luego por bloques de atención; el decodificador escribe el texto
palabra por palabra. Se usa preentrenado, sin ajustarlo: la propuesta lo deja fuera del temario y pide medir su
error en lugar de suponerlo.

**Implementación.** `faster-whisper` (la misma red sobre CTranslate2, más rápida y con menos memoria) con
`large-v3` en float16 en la T4, unos 3 GB de VRAM.

**Decisiones**

1. **Detección de idioma restringida.** Whisper calcula la probabilidad de unos 99 idiomas. Se renormaliza solo
   entre los 6 de Gapwise, para que no confunda español con gallego o portugués con español.
2. **Idioma elegido equivocado.** En las pruebas, con audio en español y el idioma fijado en inglés, Whisper
   devolvió "Yesterday I went to the market with my mother…": **tradujo** en vez de transcribir. Si eso pasara, el
   nivel se mediría sobre la traducción de Whisper y no sobre lo que dijo la persona. Por eso, si el audio está
   claramente en otro idioma (≥ 80 %), se transcribe en el detectado y se avisa.
3. **Modo mixto** (para quien cambia de idioma al hablar): el audio se corta en tramos por los silencios (detector
   de voz Silero), se detecta el idioma de cada tramo de al menos 1,5 s y cada grupo de tramos seguidos del mismo
   idioma se transcribe con su idioma. Los tramos muy cortos o dudosos heredan el idioma anterior. Una primera
   versión transcribía todo con un idioma y luego revisaba los segmentos de Whisper; falló cuando Whisper juntó
   español, alemán y francés en un solo segmento y lo transcribió entero en francés.
4. **Tiempos por palabra**, con los que se mide la fluidez.

**Fluidez** (definiciones de la propuesta):

- **Pausa larga:** hueco de más de 0,5 s entre dos palabras seguidas. No cuentan los silencios del inicio y del final.
- **Velocidad:** palabras por minuto, sin contar muletillas.
- **Muletillas:** solo sonidos de duda de cada idioma: um/uh (inglés), eh/ehm (español), äh/ähm (alemán), euh
  (francés), hum/ahn (portugués), ehm (italiano). Se excluyen palabras que también son léxico normal: "like" y
  "este" son ambiguas, y "um" es una preposición en alemán ("um 8 Uhr") y un artículo en portugués ("um dia").

**Pruebas hechas** con Whisper `small` en CPU (el notebook usa `large-v3` en la T4, que suele ser más preciso):

| Idioma (voz sintética de Google) | Detectado | Probabilidad | WER |
|---|---|---|---|
| Inglés | Inglés | 100,0 % | 0,0 % |
| Español | Español | 98,9 % | 0,0 % |
| Alemán | Alemán | 99,8 % | 0,0 % |
| Francés | Francés | 99,9 % | 0,0 % |
| Portugués | Portugués | 99,4 % | 7,1 % |
| Italiano | Italiano | 99,0 % | 0,0 % |

El único error del portugués fue "cozinhámos" → "cozinhamos" (sin tilde), que cuenta como una palabra mal.

- **Modo mixto, español + alemán + francés seguidos:** tres tramos, cada uno en su idioma (probabilidad ≥ 99,4 %) y
  bien transcrito.
- **Modo mixto, español + inglés** (voces de Windows): los 3 segmentos en español y los 2 en inglés salieron
  correctos.
- **Idioma mal elegido** (audio en español, idioma fijado en inglés): antes de la corrección, Whisper tradujo al
  inglés; ahora transcribe en español y avisa.

**Límite importante.** Voz sintética no es voz de aprendiz con acento. Whisper suele fallar más con acentos fuertes
y tiende a omitir muletillas. Eso se medirá con grabaciones propias, con transcripción y conteo de pausas hechos a
mano.

---

## 8. Generador de ejercicios con LLM

- **Modelo:** `Qwen3-8B` cuantizado a 4 bits (unos 5,5 GB), en la T4, solo con prompts y sin ajuste fino. Licencia
  Apache 2.0.
- **Entrada:** nivel, debilidades (provenientes del **diagnóstico gramatical LLM + ERRANT** sobre el texto del estudiante, o desde las anotaciones de FCE si no está disponible) y frases reales del estudiante.
  estudiante. **Salida:** ejercicios de completar y de corregir, en JSON, con su clave.
- **Verificación automática de cada ejercicio** (el LLM puede equivocarse):
  - completar: un solo hueco, la respuesta no aparece en el enunciado, y la categoría gramatical de la respuesta
    corresponde a la debilidad;
  - corregir: ERRANT (herramienta que compara una oración con su corrección y clasifica los errores) encuentra
    entre 1 y 3 cambios y al menos uno es del tipo pedido;
  - nivel: el clasificador revisa que el texto de los ejercicios esté a ±1 nivel del estudiante.
- Lo que falla se **regenera** pasándole al modelo el motivo; lo que sigue fallando se descarta.
- Un ejercicio por debilidad usa una **frase real del estudiante**, con la corrección humana como clave.
- **Calificación:** acepta mayúsculas, apóstrofos y contracciones equivalentes, y explica en español qué falta.
- **Estado:** código y 100+ pruebas con un LLM falso. No hay todavía una corrida medida en GPU (calidad de los
ejercicios, tiempo por práctica). La revisión humana de 100 ejercicios que pide la propuesta está pendiente. El diagnóstico (módulo `src/gapwise/debilidades/diagnostico.py`) puede prover las debilidades automáticamente cuando está disponible, integrándose con el generador de ejercicios.
  ejercicios, tiempo por práctica). La revisión humana de 100 ejercicios que pide la propuesta está pendiente.

---

## 9. Relación con las 11 semanas del curso

| Semana | Tema | Dónde aparece en Gapwise |
|---|---|---|
| 1 | Historia y definiciones de IA; agentes racionales | El tutor como agente racional que busca la práctica más útil para el estudiante |
| 2 | Agentes, percepción, acciones, entornos | Especificación PEAS del tutor (abajo) |
| 3 | Búsqueda informada y no informada, heurísticas | Beam search de Whisper; búsqueda de hiperparámetros; ciclo generar-verificar del LLM; búsqueda de vecinos y componentes conexas para casi duplicados |
| 4 | Fundamentos de ML, preparación de datos, aprendizaje supervisado, modelos lineales | Limpieza, normalización, deduplicación, partición sin fugas; regresión logística |
| 5 | Naïve Bayes, regresión logística, KNN, árboles, ensambles | Las 6 líneas base |
| 6 | Evaluación, comparación y selección de modelos | QWK, F1 macro, exactitud ±1, bootstrap, comparación pareada, validación cruzada por grupos, selección por validation |
| 7 | Redes neuronales, activaciones, retropropagación | Ajuste fino del transformer por descenso del gradiente; GELU y softmax |
| 8 | Deep learning, CNN, regularización, transfer learning | Transfer learning con congelamiento parcial; dropout, weight decay, early stopping; capas convolucionales del codificador de Whisper |
| 9 | Clustering y reducción de dimensionalidad | Agrupamiento de casi duplicados (componentes conexas del grafo de similitud); UMAP pendiente |
| 10 | Transformers, LLMs, atención, RAG, agentes con herramientas | RoBERTa/XLM-R, Whisper y Qwen3 son transformers; el generador usa herramientas (ERRANT, clasificador) para verificar su propio trabajo |
| 11 | IA generativa, difusión, modelos de mundo, agentes autónomos | El LLM genera ejercicios; Whisper procesa audio. No se usan modelos de difusión ni de mundo |

### Semana 1. Agente racional

Un agente racional elige, con lo que percibe, la acción que maximiza su medida de desempeño esperada. El tutor de
Gapwise percibe lo que escribe o dice el estudiante y elige qué practicar. Su medida de desempeño es que la
práctica ataque las debilidades reales al nivel adecuado. No es una regla fija para todos, como una app con la
misma ruta.

### Semana 2. Agente y entorno (PEAS)

| | Descripción |
|---|---|
| **Desempeño** (Performance) | Nivel estimado cerca del real (QWK), debilidades bien detectadas, ejercicios correctos y del nivel pedido, utilidad percibida por el estudiante |
| **Entorno** (Environment) | Estudiantes hispanohablantes, sus textos y grabaciones, en 6 idiomas |
| **Actuadores** (Actuators) | Mostrar nivel con probabilidades, mostrar diagnóstico, generar ejercicios, calificar respuestas |
| **Sensores** (Sensors) | Cuadro de texto, micrófono (vía Whisper) |

**Tipo de agente:** basado en utilidad (elige la práctica que más le sirve) con un ciclo de verificación interno.
**Entorno:** parcialmente observable (un texto no revela todo el nivel de una persona), estocástico (la misma
persona escribe distinto según la consigna), secuencial (cada práctica cambia lo que sigue), estático durante una
sesión, discreto en sus acciones, y de un solo agente.

### Semana 3. Búsqueda y heurísticas

- **Beam search** (búsqueda en haz) en el decodificador de Whisper (`beam_size = 5`): en cada paso conserva las 5
  secuencias parciales más probables en vez de explorar todas (que serían exponenciales) o quedarse solo con la mejor
  (voraz). Es una búsqueda informada con poda heurística por probabilidad.
- **Búsqueda de hiperparámetros:** una rejilla pequeña evaluada en validation.
- **Generar y verificar:** el generador de ejercicios propone, verifica con reglas y regenera lo que falla; es una
  búsqueda en el espacio de ejercicios con un test de aceptación.
- **Vecinos más cercanos** en el espacio TF-IDF y **componentes conexas** (union-find) para encontrar versiones del
  mismo ensayo.

### Semana 4. Preparación de datos y fugas

Toda la sección 3. Lo central: la partición se hace por candidato y por fuente, nunca por texto suelto, porque los
textos de una misma persona o fuente se parecen. Se encontraron y corrigieron tres fugas: duplicados entre fuentes,
las dos respuestas de un candidato de FCE y las versiones de un mismo ensayo en CAES.

### Semana 5. Modelos clásicos

Naïve Bayes, regresión logística, KNN, árboles con gradient boosting, más la línea base mayoritaria. La entropía
cruzada que minimiza la regresión logística es la misma pérdida con la que se entrena el transformer.

### Semana 6. Evaluación y selección

Métricas por nivel y no solo exactitud, cuidado con el desbalance, costo distinto de los errores (por eso QWK),
intervalos por remuestreo, comparación pareada, validación cruzada por grupos y la regla de no mirar test para
elegir.

### Semana 7. Redes neuronales

El transformer es una red neuronal: capas lineales, activaciones GELU, normalización y una salida softmax que da una
probabilidad por nivel. Se entrena con retropropagación y AdamW, con precisión mixta y escalado de gradiente para
que float16 no pierda valores pequeños.

### Semana 8. Deep learning, regularización y transfer learning

- **Transfer learning:** se parte de un modelo preentrenado en millones de textos y solo se ajusta.
- **Regularización:** congelar capas (menos parámetros libres), dropout, weight decay, early stopping. La tabla de
  épocas muestra el sobreajuste desde la época 4 y cómo el early stopping lo evita.
- **CNN:** el codificador de Whisper empieza con dos capas convolucionales sobre el espectrograma antes de la
  atención.

### Semana 9. No supervisado

El agrupamiento de casi duplicados es un clustering: se arma un grafo donde dos textos se conectan si su similitud
supera un umbral, y cada componente conexa es un grupo (equivale a un clustering jerárquico de enlace simple cortado
en ese umbral). La proyección con UMAP de los embeddings, coloreada por nivel y por fuente, que proponía la
propuesta, está pendiente.

### Semana 10. Transformers, LLMs y agentes con herramientas

- **Atención:** cada palabra mira a todas las demás para construir su representación; por eso el modelo capta
  concordancias a distancia o el uso de conectores.
- RoBERTa y XLM-R son codificadores (comprender), Qwen3 es decodificador (generar), Whisper es
  codificador-decodificador (de audio a texto).
- **Agente con herramientas:** el generador de ejercicios no confía en su propia salida; llama a ERRANT y al
  clasificador para verificarla.
- **Qué no se delega al modelo:** la clave de los ejercicios con frases del estudiante sale de la corrección humana;
  hay revisión humana de una muestra de ejercicios.
- **RAG:** no se usa todavía. La guía de nivel con el English Grammar Profile (estructuras gramaticales por nivel)
  sería una forma de recuperación para el prompt.

### Semana 11. IA generativa

El LLM es un modelo generativo de texto. No se usan modelos de difusión ni de mundo, ni agentes con visión: no hacen
falta para este problema.

---

## 10. Limitaciones y riesgos

1. **El nivel de un texto no es el nivel de una persona.** Alguien escribe simple si la consigna es fácil. El sistema
   lo dice siempre: "Es una estimación del nivel del texto, no certifica el nivel de una persona".
2. **Textos de lectura frente a textos de aprendices.** Buena parte de los datos son lecturas escritas *para*
   estudiantes. El modelo puede aprender a reconocer un estilo de texto. Por eso se reporta el test externo y el
   resultado por fuente.
3. **El español en test está inflado** por consignas distintas por nivel en CAES (sección 6.2).
4. **Idiomas con pocos datos:** portugués (481 textos, 72 en test) e italiano (806, 117 en test) tienen intervalos
   anchos. El italiano casi no tiene B2 y no tiene C1 ni C2; el español y el portugués no tienen C2. El clasificador
   avisa al usuario.
5. **Sin identificador de autor** en las fuentes de UniversalCEFR: dos textos distintos de la misma persona podrían
   quedar en train y en test. Los grupos de similitud solo cubren versiones del mismo texto.
6. **Mapeo de FCE discutible** (banda 3 como B1).
7. **Whisper:** voz sintética no es voz real; con acentos fuertes puede transcribir mal y criticar algo que se dijo
   bien. Se medirá su error con grabaciones propias.
8. **LLM:** puede inventar un error o dar una clave equivocada. Hay verificación automática y se planea revisión
   humana; no hay todavía medición en GPU.
9. **Uso:** no sirve para decidir admisiones, becas, visas ni contrataciones, ni reemplaza un examen oficial.
10. **Privacidad:** el audio se borra después de transcribirlo; las grabaciones de compañeros solo con
    consentimiento escrito.

---

## 11. Preguntas posibles del jurado

### Sobre el problema y el producto

**¿Por qué no usar simplemente un LLM grande para que diga el nivel?**
Es una de las líneas base que propone el proyecto; todavía no se ha medido. Un LLM sin ajustar no está calibrado a la
escala MCER de estos corpus, es más lento y caro por consulta, y no da probabilidades por nivel confiables. El
clasificador ajustado tarda milisegundos y se puede evaluar con métricas estándar.

**¿Qué aporta frente a un examen de nivel?**
No pretende reemplazarlo. Aporta el diagnóstico (en qué falla) y la práctica dirigida, gratis y en el momento.

**¿Quién es el usuario?**
Estudiantes hispanohablantes que aprenden inglés u otro de los 6 idiomas, como la estudiante que necesita B2 para una
beca.

### Sobre los datos

**¿Por qué esos 6 idiomas?**
Son los pedidos y los que tienen datos etiquetados con MCER en UniversalCEFR. Se tomó lo disponible y se documentó
cuántos textos y niveles tiene cada uno.

**¿Cómo evitaron las fugas de información?**
Partición por candidato en FCE, eliminación de duplicados exactos y casi duplicados, grupos de textos parecidos que
van juntos, fuentes completas como test externo, y una verificación automática de que ningún texto ni grupo aparezca
en dos particiones.

**¿Cómo descubrieron la fuga de CAES?**
El español daba 97 de QWK, demasiado bueno. Se midió la similitud de cada texto de test con su vecino más cercano en
train: en CAES la mediana era 0,85 contra 0,10–0,19 en las demás fuentes. Al leer los pares se vio que eran el mismo
ensayo con las oraciones reordenadas.

**¿Por qué descartar COPLE2?**
Cada texto aparece dos veces con dos niveles distintos (A1 y A2, por ejemplo). No hay información para saber cuál es
el correcto, y entrenar con ambos le enseñaría al modelo una contradicción.

**¿Por qué limitar CAES a 1.500 textos por nivel?**
Sin límite sería más de la mitad de los datos y el modelo optimizaría sobre todo el español.

**¿Por qué normalizar la puntuación?**
CAES e ICLE venían con un espacio antes de cada signo; ninguna otra fuente. El modelo podía reconocer la fuente por
ese detalle y no por el nivel, y un usuario real no escribe así.

**¿Los datos están balanceados?**
No. A1 y C2 tienen pocos textos. Se usan pesos por clase en la pérdida, F1 macro como métrica, y se reporta la matriz
de confusión.

### Sobre los modelos

**¿Por qué un transformer?**
Lee el texto completo con atención, capta relaciones entre palabras lejanas y viene preentrenado con millones de
textos. Los rasgos a mano solo miden lo que se les ocurrió a quienes los diseñaron.

**¿Por qué congelar la mitad de las capas?**
Hay pocos datos de aprendices. Ajustar los 125 M parámetros sobreajustaría. Las capas bajas tienen conocimiento
general del idioma; las altas se adaptan a la tarea. Además entrena en menos de 4 minutos.

**¿Por qué roberta-base y no un modelo más grande?**
Cabe con holgura en una T4 gratis, entrena rápido y es un estándar fuerte para clasificar textos en inglés. Un modelo
más grande podría rendir algo más con más costo; sería un experimento a futuro.

**¿Por qué XLM-R para los 6 idiomas y no un modelo por idioma?**
Un solo modelo comparte lo aprendido entre idiomas, lo que ayuda a los que tienen pocos datos (portugués, italiano).
Un modelo por idioma tendría muy pocos ejemplos en esos casos.

**¿Por qué los modelos clásicos dan 99 % en train?**
Memorizan: KNN con pesos por distancia y TF-IDF con miles de columnas pueden ajustarse a cada texto de train. Por eso
nunca se elige un modelo por su resultado en train.

**¿Cómo eligieron los hiperparámetros?**
Con una rejilla pequeña evaluada en validation. Test no se miró hasta el final.

**¿Probaron validación cruzada?**
Sí, de 5 pliegues por grupos para las líneas base de rasgos (KNN: QWK 68,4 ± 0,5; regresión logística: 64,5 ± 1,1). Al transformer no, porque costaría 5 entrenamientos;
se usa validation y se reporta el intervalo por remuestreo.

### Sobre las métricas

**¿Por qué QWK y no exactitud?**
Los niveles están ordenados. Confundir A2 con C1 manda a alguien a material que no entiende; confundir A2 con B1 es
un error razonable. La exactitud los cuenta igual; el QWK castiga según la distancia al cuadrado.

**¿Qué significa un QWK de 84,9?**
Acuerdo alto entre nivel real y predicho, descontando el que se daría por azar. Como referencia, la línea base
mayoritaria da 0 y un acuerdo perfecto daría 100.

**¿Y si la exactitud es solo 59,7 %, no es bajo?**
Hay 6 clases y fronteras borrosas; la línea base mayoritaria da 23,6 %. El 96 % de las predicciones cae a un nivel o
menos del real, y el sistema muestra los niveles vecinos en vez de una letra única.

**¿Cómo saben que la mejora sobre los rasgos no es suerte?**
Comparación pareada por remuestreo sobre los mismos textos de test: la diferencia es +7,6 con intervalo de +5,1 a
+10,1, que no incluye 0.

**¿Por qué el test externo da tan bajo?**
Es otra fuente, con otro tipo de texto y otra forma de etiquetar el nivel. Mide generalización real, y por eso se
reporta aunque sea incómodo.

### Sobre Whisper y la voz

**¿Entrenaron Whisper?**
No. Se usa preentrenado; la propuesta lo declara fuera del temario y pide medir su error.

**¿Cómo detecta el idioma?**
El codificador de Whisper procesa los primeros 30 s y el decodificador da una probabilidad para cada idioma. Se
renormaliza entre los 6 soportados.

**¿Qué pasa si el usuario elige mal el idioma?**
Whisper traduciría en lugar de transcribir (se comprobó). Si el audio está claramente en otro idioma, se transcribe
en el detectado y se avisa.

**¿Cómo miden las pausas?**
Con los tiempos de inicio y fin de cada palabra que da Whisper: cada hueco de más de 0,5 s entre dos palabras es una
pausa larga.

**¿Whisper transcribe las muletillas?**
Tiende a omitirlas. Hay una opción de prompt inicial con muletillas que ayuda, y se planea comparar con
CrisperWhisper, hecho para transcripción literal. Hay que medirlo con grabaciones reales.

### Sobre el LLM

**¿Cómo evitan que el LLM invente?**
Cada ejercicio pasa por reglas y por ERRANT; el nivel se revisa con el clasificador; lo que falla se regenera o se
descarta; los ejercicios con frases del estudiante usan la corrección humana como clave; y se planea revisión humana
de 100 ejercicios.

**¿Por qué Qwen3-8B?**
Abierto (Apache 2.0), multilingüe, cabe en una T4 en 4 bits y tiene un modo sin razonamiento que devuelve el JSON
directo.

### Sobre ética

**¿Qué pasa con la privacidad de las grabaciones?**
Solo con consentimiento escrito, el audio se borra después de transcribirlo y no se sube a ningún repositorio.

**¿Hay sesgos?**
Sí, posibles: Whisper rinde peor con algunos acentos y los datos vienen de ciertos perfiles de estudiantes. Se mide
el error por grupo cuando hay datos y se dice que el sistema no certifica niveles.

**¿Podría usarse para decidir becas?**
No debe. Se declara explícitamente en la propuesta y en la interfaz.

### Preguntas difíciles

**Si el modelo baja tanto en el test externo, ¿sirve?**
Sirve como orientación, con los niveles vecinos y las probabilidades visibles. La cifra que se le diría a un usuario es
la del test externo, no la de test, y mejorarla pide más textos de aprendices reales.

**¿No es trampa que el español dé 95?**
Por eso está señalado. Se encontró y se corrigió una fuga; lo que queda es, muy probablemente, que en CAES cada nivel
tuvo consignas distintas. El test externo en español (16,5) muestra que no generaliza igual.

**¿Qué harían con más tiempo?**
Entrenar y medir XLM-R, conseguir Write & Improve y Speak & Improve, hacer las grabaciones propias, medir Whisper con
acentos reales, el diagnóstico gramatical con LLM + ERRANT, la revisión humana de ejercicios y la prueba piloto.

---

## 12. Glosario

- **MCER / CEFR:** Marco Común Europeo de Referencia, escala de 6 niveles (A1 básico a C2 maestría).
- **QWK:** kappa cuadrático ponderado, acuerdo entre dos calificaciones ordenadas.
- **Fuga de información:** cuando el modelo ve en entrenamiento algo que le da la respuesta del test.
- **Ajuste fino:** seguir entrenando un modelo preentrenado con datos propios.
- **Early stopping:** parar de entrenar cuando la métrica de validation deja de mejorar.
- **Bootstrap:** remuestreo con reemplazo para estimar la variabilidad de una métrica.
- **TF-IDF:** representación de un texto por la frecuencia de sus palabras, ponderada por lo raras que son.
- **WER:** tasa de error de palabras de una transcripción (sustituciones + borrados + inserciones / palabras reales).
- **ERRANT:** herramienta que compara una oración con su corrección y clasifica los errores (tiempo verbal, artículo…).
- **Cuantización a 4 bits:** guardar los pesos con menos precisión para que el modelo ocupe menos memoria.

---

## 13. Cómo reproducir

1. Subir a Kaggle el dataset privado `gapwise-datos` con `_fce-released-dataset-1.1/` y
   `dataframe_CEFR_consolidated.csv`.
2. Importar el notebook, cambiar `REPO_URL` si hace falta, elegir *GPU T4 x2* e *Internet: on*, y **Run All**.
   - `clasificador_nivel.ipynb`: inglés.
   - `gapwise_multilingue.ipynb`: 6 idiomas + Whisper + demo.
   - `ejercicios_llm.ipynb`: generador de ejercicios.
3. En local, sin GPU: `pip install -e ".[dev]"` y `pytest` (todas las pruebas corren en CPU).

**Fuentes y citas:** UniversalCEFR (Imperial et al.); CLC FCE (Yannakoudakis, Briscoe y Medlock, 2011); ERRANT
(Bryant, Felice y Briscoe, 2017); Whisper (Radford et al., 2022); RoBERTa (Liu et al., 2019); XLM-R (Conneau et
al., 2020); Qwen3 (Qwen Team, 2025). Cada dataset de UniversalCEFR conserva su licencia y su cita original.

---

## 14. Ejecutar la app web

La app final (`src/gapwise/app.py`) tiene 4 pestañas: **Entrada**, **Diagnóstico**, **Práctica** y **Resumen**.
Detecta el idioma, estima el nivel MCER (A1–C2), genera ejercicios de práctica personalizados y califica las
respuestas. Funciona en CPU sin GPU: el nivel se estima con un estimador provisional y los ejercicios con un LLM
falso.

```powershell
# Lanzar la app web Gradio
.\.venv\Scripts\python.exe src\gapwise\app.py
```

La interfaz se abre en el navegador predeterminado. Para usar un LLM real (Qwen3-8B en 4 bits) se requiere GPU
T4 y `pip install -e ".[gpu]"`. Las pruebas corren en CPU con modelos falsos o diminutos:

```powershell
.\.venv\Scripts\python.exe -m pytest
```
