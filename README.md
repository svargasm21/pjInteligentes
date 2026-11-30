# gapwise-codigo

Código de Gapwise para dos piezas del proyecto:

1. **Generador de práctica con LLM.** Recibe el nivel, las debilidades y frases reales del usuario y produce ejercicios de completar y de corregir, con la clave verificada.
2. **Voz.** Medidas de fluidez (pausas largas, palabras por minuto, muletillas) a partir de una transcripción con tiempos por palabra. La transcripción con Whisper está pendiente (Tasks 12 y 13).

El plan completo está en `../PLAN_LLM_Y_VOZ.md`.

## Estructura

```
src/gapwise/
  entorno.py        secreto, describir_gpu, carpeta_del_proyecto, ruta_datos, ruta_cache
  contratos.py      modelos pydantic compartidos (perfil, ejercicio, práctica, voz)
  nlp.py            spaCy y ERRANT cargados una sola vez
  debilidades/      categorias.py (mapeo FCE y ERRANT), fce.py (perfiles desde FCE)
  ejercicios/       llm.py, prompts.py, generador.py, verificar.py, calificar.py
  nivel/            estimador.py (interfaz EstimadorNivel y estimador provisional)
                    datos.py (limpieza y partición sin fugas), metricas.py (métricas en %)
                    clasico.py (líneas base), transformer.py (ajuste fino en T4)
  voz/              fluidez.py
notebooks/          ejercicios_llm.ipynb (Kaggle o Colab con T4)
                    clasificador_nivel.ipynb (clasificador de nivel: Train / Validation / Test)
tests/              pruebas en CPU con un LLM falso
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

**Resultados de las líneas base**, medidos en CPU. Los hiperparámetros se eligen por QWK en validation:

| Modelo | Exactitud % (Train / Val / Test / ICLE) | QWK ×100 (Train / Val / Test / ICLE) |
|---|---|---|
| mayoritaria | 27,3 / 23,4 / 23,6 / 23,4 | 0 / 0 / 0 / 0 |
| rasgos_logreg | 41,3 / 39,6 / 40,7 / 20,5 | 68,0 / 73,9 / 73,3 / 15,3 |
| **rasgos_gboost** | 88,4 / 51,5 / **55,7** / 31,1 | 94,1 / 77,3 / **78,6** / 19,4 |
| tfidf_logreg | 99,4 / 45,1 / 42,4 / 26,4 | 99,6 / 68,8 / 68,9 / 22,6 |
| hibrido_logreg | 98,1 / 47,1 / 50,9 / 28,3 | 98,2 / 76,3 / 78,6 / 24,0 |

El intervalo de confianza del 95 % de `rasgos_gboost` en test es de 52,8 a 58,8 % de exactitud y de 75,6 a 81,3 de QWK. El transformer (`roberta-base` con 6 de 12 capas congeladas) se entrena en el notebook con la T4; sus cifras salen al correrlo.

**Limitación principal.** En textos de aprendices el rendimiento cae mucho: en FCE de test, QWK 16,8, y en el test externo ICLE, QWK 19,4, con tendencia a sobreestimar el nivel. Los modelos aprenden sobre todo de los textos de lectura nivelados, que son la mayoría de los datos.

## Cómo integrarse

- **Clasificador de nivel.** Cualquier objeto con `nombre` y `probabilidades(textos) -> np.ndarray (n, 6)` con columnas A1..C2 sirve como `estimador`. El actual (`EstimadorTfidf`) es provisional: TF-IDF + regresión logística sobre el CSV consolidado.
- **Diagnóstico gramatical.** El generador solo necesita un `PerfilDebilidades` (ver `contratos.py`). Hoy los perfiles salen de las anotaciones humanas de FCE; un diagnosticador con LLM + ERRANT tendría que producir el mismo contrato.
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
