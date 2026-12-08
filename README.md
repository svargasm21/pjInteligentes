# gapwise-codigo

Código de Gapwise:

1. **Clasificador de nivel MCER (A1–C2)** en inglés (`roberta-base`, ya entrenado) y en 6 idiomas: inglés, español, alemán, francés, portugués e italiano (`xlm-roberta-base`, pendiente de entrenar en la T4).
2. **Voz con Whisper.** Detecta el idioma hablado entre los 6, transcribe con tiempos por palabra, mide pausas, velocidad y muletillas, y soporta cambiar de idioma en una misma grabación.
3. **Generador de práctica con LLM.** Recibe el nivel, las debilidades (provenientes del **diagnóstico gramatical LLM + ERRANT** sobre el texto del estudiante, o desde las anotaciones de FCE si no está disponible) y frases reales del usuario y produce ejercicios de completar y de corregir, con la clave verificada.
4. **Demo web** con Gradio para escribir o hablar.

**Documentación completa** (decisiones, métricas, resultados, relación con el curso y preguntas de jurado): `DOCUMENTACION_PROYECTO.md`. El plan original está en `../PLAN_LLM_Y_VOZ.md`.

| Notebook | Qué hace |
|---|---|
| `notebooks/gapwise_multilingue.ipynb` | Todo en uno: datos de 6 idiomas, líneas base, XLM-R, resultados por idioma, Whisper y demo |
| `notebooks/clasificador_nivel.ipynb` | Clasificador del inglés |
| `notebooks/ejercicios_llm.ipynb` | Generador de ejercicios con Qwen3-8B |

## Estructura

```
src/gapwise/
  entorno.py        secreto, describir_gpu, carpeta_del_proyecto, ruta_datos, ruta_cache
  contratos.py      modelos pydantic compartidos (perfil, ejercicio, práctica, voz)
  nlp.py            spaCy y ERRANT cargados una sola vez
  debilidades/      categorias.py (mapeo FCE y ERRANT), fce.py (perfiles desde FCE), diagnostico.py (diagnóstico LLM + ERRANT)
  ejercicios/       llm.py, prompts.py, generador.py, verificar.py, calificar.py
  app_servicio.py   lógica pura de análisis, diagnóstico, práctica y calificación
  app.py            interfaz web con Gradio (4 pestañas: entrada, diagnóstico, práctica, resumen)
  idiomas.py        idiomas soportados, detección del idioma de un texto, muletillas por idioma
  demo.py           demo web con Gradio
  nivel/            estimador.py (interfaz EstimadorNivel y estimador provisional)
                    datos.py (limpieza y partición sin fugas), metricas.py (métricas en %)
                    clasico.py (líneas base), transformer.py (ajuste fino en T4)
                    multi_datos.py, multi_clasico.py (6 idiomas), clasificar.py (texto propio)
  voz/              transcribir.py (Whisper), fluidez.py
notebooks/          gapwise_multilingue.ipynb, clasificador_nivel.ipynb, ejercicios_llm.ipynb
tests/              pruebas en CPU con modelos falsos o diminutos
```

## Instalación local (CPU)

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
.venv\Scripts\python.exe -m spacy download en_core_web_sm
.venv\Scripts\python.exe -m pytest
```

Las pruebas no necesitan GPU. La prueba marcada `datos` usa FCE y se salta si no lo encuentra.

## Kaggle o Colab con T4

Abre `notebooks/ejercicios_llm.ipynb`. La primera celda clona este repositorio, lo instala con `pip install -e ".[gpu]"` y descarga el modelo de spaCy.

- **Kaggle:** *Settings › Accelerator › GPU T4 x2* e *Internet: on*. Sube los datos como un dataset privado llamado `gapwise-datos`, con la carpeta `_fce-released-dataset-1.1/` y `dataframe_CEFR_consolidated.csv`. Si el repo es privado, agrega el secreto `GITHUB_TOKEN`.
- **Colab:** *Entorno de ejecución › T4 GPU*. Los datos van en `MyDrive/Gapwise`.
- La T4 no tiene bfloat16: el modelo se carga en 4 bits NF4 con cómputo en float16 y atención `sdpa`.

Dónde busca los datos `ruta_datos()`: la variable `GAPWISE_DATOS` si existe; si no, `/kaggle/input/gapwise-datos` en Kaggle, `/content/drive/MyDrive/Gapwise` en Colab y `../Gapwise` en local.

## Uso

```python
from gapwise.debilidades import fce
from gapwise.ejercicios.llm import QwenLocal
from gapwise.ejercicios.generador import Generador
from gapwise.ejercicios.calificar import calificar
from gapwise.nivel import EstimadorTfidf

perfiles = list(fce.perfiles_de_split("dev"))
gen = Generador(QwenLocal(), estimador=EstimadorTfidf.entrenar_o_cargar())
practica = gen.generar(perfiles[0])                    # personalizada
generica = gen.generar(perfiles[0], modo="generico")   # línea base
print(practica.model_dump_json(indent=2))
print(calificar(practica.ejercicios[0], "went"))
```

## Clasificador de nivel

`notebooks/clasificador_nivel.ipynb` termina el clasificador de `Gapwise/ProyectoFinal.ipynb`. Usa el mismo CSV y reporta cada modelo en Train, Validation, Test y un test externo, en %.

**Partición sin fugas** (`nivel/datos.py`):
- Se eliminan 143 textos duplicados y se descartan las 4 filas de 2 textos con niveles en conflicto: quedan 8.169 textos.
- FCE se parte por candidato con la partición oficial del corpus (dev hace de validation).
- ICLE queda completo como test externo.
- El resto se parte 70/15/15 estratificado por fuente y nivel.
- Resultado: train 5.762 (70,5 %), validation 942 (11,5 %), test 977 (12,0 %), test externo 488 (6,0 %).

**Resultados** (corrida en Kaggle con T4; `resultados/clasificador_resumen.json`). Todo en %, el QWK multiplicado por 100. Los hiperparámetros y el modelo final se eligen por QWK en validation:

| Modelo | Exactitud (Train / Val / Test / ICLE) | QWK ×100 (Train / Val / Test / ICLE) |
|---|---|---|
| mayoritaria | 27,3 / 23,4 / 23,6 / 23,4 | 0 / 0 / 0 / 0 |
| rasgos_logreg | 41,3 / 39,6 / 40,7 / 20,5 | 68,0 / 73,9 / 73,3 / 15,3 |
| rasgos_gboost | 98,3 / 51,5 / 55,5 / 37,3 | 99,3 / 77,1 / 77,3 / 23,1 |
| tfidf_logreg | 99,4 / 45,4 / 42,5 / 26,2 | 99,7 / 69,1 / 69,1 / 21,9 |
| hibrido_logreg | 98,1 / 47,2 / 50,8 / 28,3 | 98,2 / 76,5 / 78,5 / 23,4 |
| **transformer** (`roberta-base`) | 71,4 / 60,6 / **59,7** / 41,0 | 89,3 / 84,7 / **84,9** / 57,4 |

**Modelo final: el transformer**, con 6 de 12 capas congeladas. Resultados en test, con intervalo de confianza del 95 % por remuestreo de textos:

| Métrica | Test | IC 95 % |
|---|---|---|
| Exactitud | 59,7 | 56,6 – 62,7 |
| Exactitud ±1 nivel | 96,0 | 94,8 – 97,1 |
| F1 macro | 61,2 | 57,8 – 64,4 |
| QWK ×100 | 84,9 | 82,9 – 86,8 |

**Frente a la línea base de rasgos** (la meta de la propuesta): el transformer supera a `rasgos_gboost` en QWK de test por +7,6 puntos (IC 95 %: +5,1 a +10,1), una diferencia que no se explica por el azar.

**Entrenamiento del transformer** (Kaggle, T4): 43,1 M de 124,7 M parámetros entrenables, unos 45 s por época y 227 s en total.

| Época | Pérdida train | Pérdida validation | Exactitud validation | QWK validation ×100 |
|---|---|---|---|---|
| 1 | 1,536 | 1,087 | 51,7 | 80,8 |
| 2 | 1,066 | 1,151 | 50,8 | 78,5 |
| **3** | 0,923 | **0,981** | **60,6** | **84,7** |
| 4 | 0,779 | 1,091 | 58,4 | 83,1 |
| 5 | 0,643 | 1,204 | 57,0 | 83,4 |

A partir de la época 3 la pérdida de train sigue bajando y la de validation sube: el modelo empieza a memorizar. El early stopping (paciencia 2) paró en la época 5 y se conservó el modelo de la época 3. Ya en la época 1 el QWK de validation (80,8) superaba al mejor de los rasgos (77,1). El test (84,9) coincide con el QWK de validation (84,7), así que elegir la mejor época sobre validation no infló la cifra de test.

**Lectura de los resultados**
- **Sobreajuste.** Los modelos clásicos memorizan (cerca de 98–99 % en train contra 42–55 % en test). El transformer no: 71 % en train contra 60 % en validation y test, gracias al congelamiento parcial, el weight decay y el early stopping.
- **Test externo (ICLE, ensayos de aprendices de otra fuente).** Es la cifra más cercana al uso real y la más baja: exactitud 41,0 %, 89,1 % con ±1 nivel, QWK 57,4. Aun así, el transformer más que duplica el QWK de los rasgos (23,1). El F1 macro de ICLE (36,1) está deprimido porque esa fuente no tiene A1 y casi no tiene A2.
- **Dónde falla.** En el test normal la mayoría de los errores caen en el nivel vecino (96 % está a ±1). Los textos de aprendices siguen siendo más difíciles que los textos de lectura nivelados, que son la mayoría de los datos de entrenamiento.
- **Reproducibilidad.** `rasgos_gboost` dio cifras algo distintas en CPU local y en Kaggle (otra versión de scikit-learn y otros hiperparámetros elegidos), así que sus números varían unos puntos entre máquinas.

## Seis idiomas y voz

`notebooks/gapwise_multilingue.ipynb` hace todo en un solo notebook. Datos: el CSV del inglés más UniversalCEFR (se descarga solo). Detalle de fuentes y decisiones en `DOCUMENTACION_PROYECTO.md`, secciones 3 y 7.

**Líneas base en 6 idiomas** (CPU local, QWK ×100, Train / Validation / Test / Test externo):

| Modelo | QWK | Exactitud % en test |
|---|---|---|
| mayoritaria | 0 / 0 / 0 / 0 | 26,8 |
| caracteres + Naïve Bayes | 46,1 / 46,9 / 42,4 / 19,3 | 43,6 |
| rasgos + regresión logística | 64,7 / 64,4 / 66,9 / 29,0 | 39,7 |
| rasgos + KNN | 99,9 / 70,5 / 72,3 / 31,7 | 51,9 |
| rasgos + gradient boosting | 76,7 / 69,6 / 73,2 / 32,0 | 50,7 |
| **caracteres + regresión logística** | 95,7 / 79,8 / **82,1** / 31,5 | **65,6** |

El transformer XLM-R se entrena al correr el notebook en Kaggle. El español sale muy alto en test (95,6) por las consignas de CAES; ver la sección 6.2 de la documentación.

**Clasificar en cualquier idioma desde la terminal:**

```powershell
.venv\Scripts\python.exe -m gapwise.nivel.clasificar --modelo modelos/clasificador_multilingue --idioma auto "Ayer fui al parque con mis amigos."
```

**Voz desde Python:**

```python
from gapwise.voz.transcribir import TranscriptorWhisper, analizar_audio
tr = TranscriptorWhisper("large-v3")          # en CPU: TranscriptorWhisper("small")
r = analizar_audio(tr, "grabacion.m4a", idioma="auto", modo_mixto=True, borrar_audio=True)
r["transcripcion"].texto, r["idioma"], r["fluidez"]
```

## Cómo integrarse

- **Clasificador de nivel.** Cualquier objeto con `nombre` y `probabilidades(textos) -> np.ndarray (n, 6)` con columnas A1..C2 sirve como `estimador`. El actual (`EstimadorTfidf`) es provisional: TF-IDF + regresión logística sobre el CSV consolidado.
- **Diagnóstico gramatical.** El generador necesita un `PerfilDebilidades` (ver `contratos.py`). **Ahora el diagnóstico está implementado** en `src/gapwise/debilidades/diagnostico.py`: integra LLM + ERRANT para producir el perfil a partir del texto del estudiante. El diagnosticador cumple el contrato `PerfilDebilidades` y alimenta automáticamente al generador de ejercicios cuando está disponible. Hoy los perfiles pueden salir tanto de las anotaciones humanas de FCE como del diagnóstico automático LLM.
- **App.** `Practica`, `Ejercicio` y `Resultado` se serializan a JSON con `.model_dump_json()`.

## Datos y licencias

Ningún dato entra al repositorio (`.gitignore` los excluye):

- **CLC FCE v1.1** (Cambridge): uso no comercial. Se lee desde `ruta_datos()`.
- **English Grammar Profile** (Cambridge/English Profile): uso académico con cita; se descargará al ejecutar (Task 8).
- **Pesos de CrisperWhisper**: licencia no comercial de investigación (Task 13).
- **Grabaciones de personas**: solo con consentimiento escrito; se borran después de transcribirlas.

Citas:

- Yannakoudakis, H., Briscoe, T. y Medlock, B. (2011). *A New Dataset and Method for Automatically Grading ESOL Texts*. ACL.
- Bryant, C., Felice, M. y Briscoe, T. (2017). *Automatic annotation and evaluation of error types for grammatical error correction*. ACL.
- Nicholls, D. (2003). *The Cambridge Learner Corpus: error coding and analysis for lexicography and ELT*. Corpus Linguistics.

## Decisiones y limitaciones conocidas

- **Nivel de FCE.** Se usa el mismo mapeo de bandas del notebook del compañero para ser consistentes con el CSV. FCE es un examen B2 y ese mapeo deja la banda 3 (aprobado) como B1 y nunca produce C2.
- **Ejemplos del prompt.** Son ejemplos escritos a mano, uno de cada tipo por categoría, y pasan las mismas verificaciones que los ejercicios generados. El plan decía construirlos desde FCE train, pero FCE tiene errores, no ejercicios.
- **ERRANT y la puntuación.** ERRANT etiqueta como `R:OTHER` cambios que solo agregan una coma; por eso se compara antes sin puntuación ni mayúsculas.
- **Estimador provisional.** Ordena bien los textos pero comprime los niveles hacia el centro (un texto tipo C2 sale cerca de B2). Se usa con tolerancia de 1 nivel.


## Ejecutar la app web (Gradio)

La app tiene 4 pestañas: **Entrada**, **Diagnóstico**, **Práctica** y **Resumen**. Detecta el idioma, estima el nivel MCER (A1–C2), genera ejercicios de práctica y califica las respuestas.

```powershell
# Lanzar la app web Gradio
.\.venv\Scripts\python.exe src\gapwise\app.py
```

La interfaz abre en el navegador predeterminado. Funciona en CPU sin necesidad de GPU: el nivel se estima con un estimador provisional y los ejercicios se generan con un LLM falso. Para usar un LLM real (Qwen3-8B en 4 bits) se requiere GPU T4 y `pip install -e ".[gpu]"`.

Las pruebas corren en CPU con modelos falsos o diminutos:

```powershell
.\.venv\Scripts\python.exe -m pytest
```
