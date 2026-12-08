# Gapwise: guía completa de la app

Equipo GapwiseTeam. Proyecto final de Sistemas Inteligentes, Universidad Nacional de Colombia.
Estado descrito: **8 de diciembre de 2026**, ya reorganizado en `backend/` y `frontend/` (todavía sin commit).

Esta guía explica **cómo funciona la app**, con qué está hecha, dónde está cada cosa y qué temas del curso
aparecen en el código. Los temas del curso solo se **nombran y conectan** con el código; su explicación teórica
queda para tu proyecto de aprendizaje.

> Los diagramas usan Mermaid. En IntelliJ, si ves el texto en vez del dibujo, activa Mermaid en
> *Settings › Languages & Frameworks › Markdown*.

## Índice
1. [La app en dos minutos](#1-la-app-en-dos-minutos)
2. [Qué funciona hoy y qué no](#2-qué-funciona-hoy-y-qué-no)
3. [Arquitectura](#3-arquitectura)
4. [Qué pasa cuando usas cada función](#4-qué-pasa-cuando-usas-cada-función)
5. [Tecnologías](#5-tecnologías)
6. [Organización de carpetas](#6-organización-de-carpetas)
7. [Descripción de archivos](#7-descripción-de-archivos)
8. [La API](#8-la-api)
9. [Configuración y límites](#9-configuración-y-límites)
10. [Seguridad y privacidad](#10-seguridad-y-privacidad)
11. [Datos, modelos y cifras](#11-datos-modelos-y-cifras)
12. [Temas de Sistemas Inteligentes y su lugar en el código](#12-temas-de-sistemas-inteligentes-y-su-lugar-en-el-código)
13. [Cómo ejecutarlo y probarlo](#13-cómo-ejecutarlo-y-probarlo)
14. [Cómo se construyó (agentes de Claude Code)](#14-cómo-se-construyó-agentes-de-claude-code)
15. [Pendientes y limitaciones](#15-pendientes-y-limitaciones)
16. [Glosario](#16-glosario)

---

## 1. La app en dos minutos

Una persona **escribe o habla** en otro idioma. Gapwise:

1. **Estima el nivel** del texto en la escala MCER (A1 a C2), con la probabilidad de cada nivel.
2. Si habló, **transcribe** el audio, detecta el idioma y **mide la fluidez** (pausas, velocidad, muletillas).
3. Le deja **elegir de 1 a 3 temas flojos** (tiempos verbales, artículos…) y le **genera ejercicios** en inglés.
4. **Califica** cada respuesta y explica en español.

No hay cuentas ni historial: **no se guarda nada**. Y el nivel es una *estimación del texto*, no un certificado
de la persona.

El proyecto tiene dos capas:

| Capa | Qué es | Dónde |
|---|---|---|
| **El cerebro** | Los modelos y la lógica. Existía antes de la web | `backend/src/gapwise/` (`dominio`, `servicios`, `infraestructura`) |
| **La app web** | Lo que permite usar ese cerebro desde un navegador | `backend/src/gapwise/api/` y `frontend/` |

---

## 2. Qué funciona hoy y qué no

| Función | Solo en tu PC | Con `-Modal` (motor en GPU) |
|---|---|---|
| Nivel de texto en los 6 idiomas | ✅ XLM-R entrenado por ustedes (incluye inglés) | ✅ Mismo modelo |
| Voz: transcripción y fluidez | ⚠️ Whisper `small` en CPU | ✅ Whisper `large-v3` |
| Práctica | ⚠️ Ejercicios de ejemplo escritos a mano | ✅ Qwen3-8B con segunda revisión. Algunos ejercicios pueden salir mal |
| Calificación | ✅ | ✅ |
| Pasarela en Render | ❌ No desplegada (no es necesaria: la web corre en tu PC) | |

> **Antes de la sustentación:** enciende el motor unos 5 minutos antes, y prueba la voz con tu micrófono real
> (hasta ahora se probó con voz sintética).

---

## 3. Arquitectura

La app web son **tres piezas**:

| Pieza | Qué hace | Analogía |
|---|---|---|
| **Frontend** (React) | Lo que ves y tocas en el navegador | El salón del restaurante |
| **Pasarela** (FastAPI, ligera) | Pide el código de acceso, valida y reenvía. **No tiene modelos** | El mesero |
| **Motor** (FastAPI, pesado) | Carga los modelos y hace los análisis | La cocina |

El navegador **solo habla con la pasarela**. La pasarela es la única que habla con el motor, con una clave
secreta. Se separan porque el hosting gratuito de la web (Render, 512 MB) no puede cargar modelos de varios GB.

### En tu PC

```mermaid
flowchart LR
  N[Navegador] -->|http://127.0.0.1:8000| P[Pasarela :8000<br/>Python 3.15<br/>sirve frontend/dist]
  P -->|X-Gapwise-Secreto| M[Motor :8001<br/>Python 3.12<br/>CPU]
  M --> X[XLM-R]
  M --> W[Whisper small]
  M --> E[Ejercicios de ejemplo]
```

### Con el motor en Modal (la web puede correr en tu PC o en Render)

```mermaid
flowchart LR
  N[Navegador] -->|HTTPS + código de acceso| R[Pasarela en Render<br/>+ frontend]
  R -->|HTTPS + secreto| MO[Motor en Modal<br/>GPU T4, se apaga sin uso]
  MO --> V[(Volume de Modal<br/>pesos de los modelos)]
  MO --> X[XLM-R]
  MO --> W[Whisper large-v3]
  MO --> Q[Qwen3-8B]
```

**Por qué Modal y no Colab o Kaggle:** Kaggle bloquea los túneles en general y Colab gratuito prohíbe servir
aplicaciones web desde el notebook. Colab y Kaggle se siguen usando para **entrenar**.

---

## 4. Qué pasa cuando usas cada función

### 4.1 Entrar con el código
1. Escribes el código en la pantalla (`frontend/src/paginas/Codigo.tsx`).
2. La pasarela lo compara (`api/pasarela/rutas.py`, `api/pasarela/sesion.py`). Tras 5 fallos en 10 minutos, bloquea.
3. Si es correcto, te da una **cookie firmada** de 8 horas. No se crea ningún usuario.

### 4.2 Estado del motor
La cabecera muestra `apagado`, `encendiendo` o `listo`. La pasarela **deduce** el estado sin preguntar al motor
cuando lleva rato sin uso, porque en Modal preguntar lo despertaría y gastaría créditos
(`api/pasarela/cliente_motor.py`). El botón "Encender" lo despierta.

### 4.3 Analizar texto (respuesta inmediata)

```mermaid
sequenceDiagram
  participant N as Navegador
  participant P as Pasarela
  participant M as Motor
  N->>P: POST /api/nivel {texto, idioma}
  P->>P: origen, sesión, tamaño
  P->>M: POST /motor/nivel + secreto
  M->>M: detectar idioma, normalizar, XLM-R
  M-->>P: nivel, probabilidades, avisos
  P-->>N: ResultadoNivel
```

Dentro del motor (`api/motor/servicio.py`):
- Si no eliges idioma, se detecta por las palabras del texto (`dominio/idiomas.py`).
- Se normaliza la puntuación igual que al entrenar (`servicios/nivel/multi_datos.py`).
- El transformer devuelve 6 probabilidades (A1…C2); gana la mayor y se muestran los niveles vecinos
  (`servicios/nivel/clasificar.py`).
- Avisos: texto de menos de 30 palabras, texto muy largo, modelo poco seguro, idioma o niveles sin entrenar.
- Si el idioma no estaba en el entrenamiento, **no inventa un nivel**.

### 4.4 Analizar voz (trabajo en segundo plano)

El audio tarda, así que no se espera la respuesta en la misma petición:

```mermaid
sequenceDiagram
  participant N as Navegador
  participant P as Pasarela
  participant M as Motor
  N->>P: POST /api/voz (audio)
  P->>M: POST /motor/trabajos/voz
  M-->>N: id del trabajo
  loop cada 2 s
    N->>P: GET /api/trabajos/{id}
    P->>M: ¿cómo va?
  end
  M-->>N: transcripción, idioma, fluidez, nivel
```

Pasos en el motor:
1. El audio se decodifica **en memoria** a 16 kHz (`api/motor/audio.py`).
2. Whisper detecta el idioma solo entre los 6 soportados y transcribe con el tiempo de cada palabra
   (`servicios/voz/transcribir.py`).
3. Con esos tiempos se calculan pausas de más de 0,5 s, palabras por minuto y muletillas (`servicios/voz/fluidez.py`).
4. Se estima el nivel de la transcripción.
5. El audio se descarta.

Los trabajos esperan en una **cola** (`api/motor/cola.py`): uno a la vez, máximo 6 esperando, la voz con prioridad.

### 4.5 Práctica (trabajo en segundo plano)
1. Eliges de 1 a 3 temas y un nivel (`paginas/Practicar.tsx`).
2. La pasarela arma un `PerfilDebilidades` con `fuente="manual"`. El navegador **no envía texto libre** al LLM.
3. En tu PC: `api/motor/ejemplos.py` devuelve ejercicios fijos.
4. Con GPU: `servicios/ejercicios/generador.py` hace este ciclo:

```mermaid
flowchart LR
  A[Prompt con nivel y debilidad] --> B[Qwen3 genera JSON]
  B --> C{¿JSON válido?}
  C -- no --> B
  C -- sí --> D{Verificar: reglas,<br/>spaCy, ERRANT, nivel}
  D -- falla --> B
  D -- pasa --> E[Práctica con respuestas]
```

Como eliges los temas a mano, es práctica **sobre un tema**, no un diagnóstico de tus errores.

### 4.6 Calificar
`servicios/ejercicios/calificar.py` normaliza mayúsculas, apóstrofos y contracciones ("don't" = "do not"), compara con las
respuestas válidas, usa ERRANT en los ejercicios de corregir y explica en español. No usa ningún modelo grande.

---

## 5. Tecnologías

### Inteligencia artificial y datos
| Tecnología | Para qué se usa |
|---|---|
| Python | Lenguaje de todo el backend |
| PyTorch + Transformers | Entrenar y ejecutar XLM-R, RoBERTa y Qwen3 |
| XLM-R (`xlm-roberta-base`) | Clasificador de nivel multilingüe |
| RoBERTa (`roberta-base`) | Clasificador de nivel solo inglés |
| faster-whisper (Whisper) | Voz a texto |
| Qwen3-8B (4 bits, bitsandbytes) | Generar ejercicios |
| scikit-learn | Modelos clásicos de comparación y métricas |
| spaCy + ERRANT | Análisis gramatical y clasificación de errores en inglés |
| pandas, NumPy | Manejo de datos |
| Hugging Face Hub | Descargar modelos y UniversalCEFR |

### Aplicación web
| Tecnología | Para qué se usa |
|---|---|
| FastAPI + Uvicorn | Las dos APIs (pasarela y motor) y su servidor |
| Pydantic v2 | Validar los datos que entran y salen |
| httpx | La pasarela llama al motor |
| React 19 + TypeScript | La interfaz |
| Vite | Compilar y servir el frontend en desarrollo |
| openapi-typescript + openapi-fetch | Los tipos del frontend se **generan** desde la API |
| CSS propio (variables) | Diseño, modo claro y oscuro; sin librerías de UI |
| MediaRecorder y AnalyserNode | Grabar del micrófono y mostrar el nivel de audio |

### Pruebas, despliegue y herramientas
| Tecnología | Para qué se usa |
|---|---|
| pytest | Pruebas de Python |
| Vitest, Testing Library, MSW | Pruebas del frontend con una API simulada |
| ESLint | Revisar el estilo del código |
| Modal | GPU en la nube para el motor |
| Render | Hosting de la pasarela y el frontend |
| Colab / Kaggle | Entrenar los modelos con GPU gratis |
| Gradio | Demo original en notebook (la web nueva no lo usa) |
| IntelliJ IDEA + Claude Code | Desarrollo |

---

## 6. Organización de carpetas

```
pjInteligentes/
├── backend/                 ← todo el Python
│   ├── src/gapwise/
│   │   ├── dominio/         contratos de datos, categorías de error, idiomas
│   │   ├── servicios/       nivel/  voz/  ejercicios/  debilidades/
│   │   ├── infraestructura/ entorno, spaCy/ERRANT, LLM
│   │   └── api/             pasarela/  motor/  comun/
│   ├── tests/
│   └── pyproject.toml
├── frontend/                ← la interfaz React
├── scripts/                 levantar la app local; prueba de Modal
├── notebooks/               entrenamiento en Colab o Kaggle
├── docs/                    esta guía; docs/web/ (requisitos, diseño, API, plan)
├── resultados/              métricas de los entrenamientos (JSON)
├── modelos/                 pesos entrenados (NO va a git)
├── .claude/                 agentes, skill, permisos y hook de Claude Code
├── .venv/                   Python 3.15: pasarela y pruebas (NO va a git)
└── .venv312/                Python 3.12: motor con voz (NO va a git)
```

**Regla de dependencias** (como en una arquitectura por capas de Spring): `api` usa `servicios`; `servicios` usa
`dominio` e `infraestructura`; `dominio` no usa ninguna otra capa.

Fuera del proyecto, `..\Gapwise\` guarda los datos (CSV y corpus FCE). **Nunca entran al repositorio** por
licencia.

---

## 7. Descripción de archivos

### 7.1 Raíz y empaquetado
| Archivo | Qué es |
|---|---|
| `README.md` | Presentación, instalación y resultados |
| `DOCUMENTACION_PROYECTO.md` | Decisiones, métricas, curso y preguntas de jurado. Anterior a la web: dice que XLM-R y la app están pendientes |
| `CLAUDE.md` | Instrucciones que Claude Code lee siempre |
| `.gitignore` | Excluye datos, modelos, audio, secretos |
| `backend/pyproject.toml` | Dependencias y extras (`gpu`, `voz`, `demo`, `web`, `dev`); es tu `pom.xml` |
| `backend/requisitos-pasarela.txt` | Lo único que instalará Render |

### 7.2 Dominio, servicios e infraestructura (`backend/src/gapwise/`)
| Archivo | Qué hace |
|---|---|
| `dominio/contratos.py` | Los "formularios" de datos compartidos: `PerfilDebilidades`, `Ejercicio`, `Practica`, `Resultado`, `Transcripcion`, `MedidasFluidez` |
| `dominio/categorias.py` | Las categorías de error y su equivalencia FCE y ERRANT |
| `dominio/idiomas.py` | Idiomas soportados, detección del idioma de un texto, muletillas |
| `servicios/nivel/datos.py` | Limpieza y partición sin fugas del inglés |
| `servicios/nivel/multi_datos.py` | Carga de 6 idiomas, normalización, casi duplicados |
| `servicios/nivel/clasico.py` | Modelos clásicos de comparación (inglés) |
| `servicios/nivel/multi_clasico.py` | Modelos clásicos multilingües y validación cruzada |
| `servicios/nivel/transformer.py` | Entrenar, guardar y cargar el transformer |
| `servicios/nivel/metricas.py` | Exactitud, QWK, F1 macro, intervalos por remuestreo |
| `servicios/nivel/clasificar.py` | Clasificar un texto y armar avisos |
| `servicios/nivel/estimador.py` | Interfaz común de estimadores y uno provisional (TF-IDF) |
| `servicios/voz/transcribir.py` | Whisper, idioma hablado, modo mixto |
| `servicios/voz/fluidez.py` | Pausas, velocidad, muletillas |
| `servicios/ejercicios/prompts.py` | Instrucciones que se le dan al LLM, con ejemplos |
| `servicios/ejercicios/generador.py` | Ciclo generar, validar, verificar, regenerar |
| `servicios/ejercicios/verificar.py` | Reglas que debe cumplir cada ejercicio |
| `servicios/ejercicios/calificar.py` | Calificar la respuesta del estudiante |
| `servicios/debilidades/fce.py` | Perfiles de debilidad desde el corpus FCE |
| `infraestructura/entorno.py` | Detecta local, Colab o Kaggle; rutas de datos y secretos |
| `infraestructura/nlp.py` | Carga spaCy y ERRANT una sola vez |
| `infraestructura/llm.py` | Conexión con Qwen3 (y un LLM falso para pruebas) |

### 7.3 API (`backend/src/gapwise/api/`)
| Archivo | Qué hace |
|---|---|
| `esquemas.py` | Forma de cada petición y respuesta de la API |
| `demo.py` | Demo original con Gradio |
| `comun/limites.py` | Todos los números: tamaños, plazos, intentos |
| `comun/errores.py` | Códigos de error y mensajes en español |
| `comun/secreto.py` | Clave compartida pasarela ↔ motor |
| `pasarela/app.py` | Arranca la pasarela |
| `pasarela/rutas.py` | Las rutas `/api/...` |
| `pasarela/config.py` | Lee variables de entorno y se niega a arrancar si son débiles |
| `pasarela/contexto.py` | Comprobaciones comunes: origen, sesión, IP |
| `pasarela/sesion.py` | Cookie firmada y límite de intentos |
| `pasarela/seguridad.py` | Cabeceras de seguridad y tope de tamaño |
| `pasarela/cliente_motor.py` | Llama al motor y deduce su estado |
| `pasarela/estaticos.py` | Textos de ejemplo escritos para Gapwise |
| `pasarela/exportar_openapi.py` | Genera `frontend/openapi.json` |
| `motor/app.py` | Las rutas `/motor/...` |
| `motor/servicio.py` | Conecta cada ruta con la capa de servicios |
| `motor/modelos.py` | Carga los modelos; si uno falla, los demás siguen |
| `motor/cola.py` | Cola de trabajos de voz y práctica |
| `motor/audio.py` | Decodifica el audio sin escribir en disco |
| `motor/config.py` | Variables de entorno del motor |
| `motor/ejemplos.py` | Práctica de ejemplo para desarrollo |
| `motor/falsos.py` | Modelos falsos para pruebas |
| `motor/modal_app.py` | Despliegue en Modal |

### 7.4 Frontend (`frontend/`)
| Archivo | Qué hace |
|---|---|
| `index.html`, `src/main.tsx` | Punto de entrada |
| `src/App.tsx` | Estructura general, navegación y sesión |
| `src/estilos.css`, `src/tokens.css` | Diseño: colores, espacios, modo oscuro |
| `src/formato.ts`, `src/textos.ts`, `src/enfoque.ts` | Porcentajes con coma, nombres, foco accesible |
| `src/api/esquema.ts` | **Generado**; no se edita a mano |
| `src/api/cliente.ts`, `tipos.ts` | Llamadas a la API y manejo de errores |
| `openapi.json` | El contrato entre frontend y backend |
| `vite.config.ts` | Compilación, pruebas y proxy `/api` |

| Pantalla (`src/paginas/`) | Contenido |
|---|---|
| `Codigo.tsx` | Código de acceso |
| `Inicio.tsx` | Estado del motor y accesos |
| `AnalizarTexto.tsx` | Escribir y ver el nivel |
| `AnalizarVoz.tsx` | Grabar o subir audio |
| `Practicar.tsx` | Temas, ejercicios y calificación |
| `AcercaDe.tsx` | Explicación para el jurado (sin código) |

| Componentes (`src/componentes/`) | Función |
|---|---|
| `Encabezado`, `PildoraMotor`, `EstadoMotor`, `MotivoMotor`, `Cronometro` | Cabecera y estado del motor |
| `ResultadoNivelVista`, `BarrasProbabilidad`, `AvisoEstimacion`, `ListaAvisos` | Resultado del nivel |
| `Grabador`, `Transcripcion`, `FluidezVista` | Voz |
| `SelectorIdioma`, `SelectorNivel`, `SelectorDebilidades`, `TarjetaEjercicio`, `BandaDesarrollo` | Entradas y práctica |
| `Alerta`, `Icono` | Piezas generales |

| Hooks (`src/hooks/`) | Función |
|---|---|
| `useSalud` | Consulta el estado cada 15 s |
| `useTrabajo` | Sondea un trabajo hasta que termina |
| `useCarga`, `useAhora`, `useTiempoEncendiendo` | Cargas y cronómetros |

### 7.5 Pruebas, notebooks y scripts
| Archivo o grupo | Qué es |
|---|---|
| `tests/test_nivel*.py` | Datos, modelos y métricas del clasificador |
| `tests/test_transcribir.py`, `test_fluidez.py`, `test_idiomas.py` | Voz e idiomas |
| `tests/test_generador.py`, `test_verificar.py`, `test_calificar.py`, `test_llm.py` | Ejercicios |
| `tests/test_fce.py`, `test_errant.py`, `test_entorno.py`, `test_demo.py` | Resto del núcleo |
| `tests/test_api_*.py` | Pasarela, motor, contrato e integración |
| `frontend/src/**/*.test.ts(x)` | Frontend, incluida una prueba de privacidad |
| `notebooks/gapwise_multilingue.ipynb` | Entrena XLM-R y prueba Whisper |
| `notebooks/clasificador_nivel.ipynb` | Entrena RoBERTa en inglés |
| `notebooks/ejercicios_llm.ipynb` | Genera ejercicios con Qwen3 |
| `scripts/levantar_local.ps1` | Levanta toda la app en tu PC |
| `scripts/modal_hola.py` | Prueba mínima de Modal |

### 7.6 Documentos de la web (`docs/web/`)
| Archivo | Contenido |
|---|---|
| `requisitos.md` | Qué debe hacer la app (`RF-xx`) |
| `arquitectura.md` | Decisiones técnicas |
| `api.md` | Cada ruta, sus datos y errores |
| `plan.md` | Fases F0 en adelante |
| `verificaciones.md` | Mediciones reales de Modal |
| `motor.md` | Variables del motor |
| `diseno/` | Sistema de diseño y maquetas |

---

## 8. La API

### Pasarela (la usa el navegador)
| Ruta | Para qué |
|---|---|
| `POST /api/acceso`, `GET /api/sesion`, `POST /api/salir` | Código y sesión |
| `GET /api/salud`, `POST /api/motor/encender` | Estado y encendido |
| `GET /api/idiomas`, `/api/debilidades`, `/api/ejemplos` | Listas de la interfaz |
| `POST /api/nivel` | Nivel de un texto |
| `POST /api/voz` | Crear un análisis de voz |
| `POST /api/practica` | Crear una práctica |
| `GET /api/trabajos/{id}` | Avance y resultado |
| `POST /api/calificar` | Calificar una respuesta |

### Motor (solo lo usa la pasarela)
`GET /motor/salud`, `POST /motor/nivel`, `POST /motor/calificar`, `POST /motor/trabajos/voz`,
`POST /motor/trabajos/practica`, `GET /motor/trabajos/{id}`.

---

## 9. Configuración y límites

Todo se configura con **variables de entorno**; ningún secreto está en el código.

| Variable | Dónde | Para qué |
|---|---|---|
| `GAPWISE_CODIGO_ACCESO` | Pasarela | Código de entrada (mínimo 12 caracteres) |
| `GAPWISE_MOTOR_URL` | Pasarela | Dirección del motor |
| `GAPWISE_MOTOR_SECRETO` | Ambos | Clave compartida (mínimo 32) |
| `GAPWISE_ENTORNO` | Ambos | `desarrollo` o `produccion` |
| `GAPWISE_MODELO_NIVEL` | Motor | Carpeta del clasificador |
| `GAPWISE_WHISPER_MODELO` | Motor | `small`, `large-v3`… |
| `GAPWISE_LLM` | Motor | `qwen`, `ejemplos` o `ninguno` |

| Límite | Valor |
|---|---|
| Texto | 6.000 caracteres |
| Audio | 10 MB y 150 s (grabación en la interfaz: 120 s) |
| Sesión | 8 horas |
| Intentos de código | 5 cada 10 minutos |
| Cola | 6 esperando, 1 trabajo por sesión |
| Plazos de proceso | texto 15 s, voz 120 s, práctica 420 s |

---

## 10. Seguridad y privacidad

- El audio se procesa en memoria y no se escribe en disco.
- No hay base de datos, cuentas ni historial; el navegador tampoco guarda nada.
- Sin código no se llega al motor.
- El motor rechaza toda petición sin el secreto.
- Se comprueba el origen de las peticiones y el tamaño de lo enviado.
- El frontend no contiene la dirección del motor ni secretos (hay una prueba que lo revisa).
- **Licencias:** FCE y casi todas las fuentes de datos son de uso **no comercial**.
- Falta pasar la revisión de seguridad (`security-privacy-reviewer`) antes de publicar.

---

## 11. Datos, modelos y cifras

**QWK** es la métrica principal: va de 0 (azar) a 100 (perfecto) y castiga más los errores lejanos.

### Seis idiomas, XLM-R (el modelo que usa la app)
13.070 textos de entrenamiento, 2.507 de validación, 2.575 de test y 1.632 de test externo.

| Evaluación | Exactitud | A ±1 nivel | QWK |
|---|---|---|---|
| Test | 69,9 % | 96,4 % | 87,9 |
| Test externo (fuentes nunca vistas) | 35,4 % | 84,3 % | 49,1 |

QWK en test por idioma: español 96,8 · alemán 84,6 · inglés 82,5 · francés 76,3 · italiano 68,6 · portugués 66,7.
En portugués, un modelo clásico (regresión logística de caracteres, 73,5) supera al transformer.

**Cómo leerlo con honestidad:** el test externo es lo más parecido a un usuario real y es **mucho más bajo**.
Además, el español en test está inflado porque en el corpus CAES cada nivel respondió consignas distintas.
El italiano casi no tiene B2 ni nada de C1 y C2; español y portugués no tienen C2.

---

## 12. Temas de Sistemas Inteligentes y su lugar en el código

Solo temas y conexión, para que pidas la explicación en tu proyecto de aprendizaje.

| Semana | Tema | Dónde está en el código |
|---|---|---|
| 1 | Definiciones de IA, agente racional | El tutor completo: `api/motor/servicio.py` + `servicios/ejercicios/generador.py` |
| 2 | Agentes y entornos, especificación PEAS | Sensores: texto y micrófono (`frontend/src/paginas/`); actuadores: resultados, ejercicios, calificación |
| 3 | Búsqueda en haz (beam search) | Whisper, `servicios/voz/transcribir.py` |
| 3 | Búsqueda de hiperparámetros en rejilla | `servicios/nivel/clasico.py`, `servicios/nivel/multi_clasico.py` |
| 3 | Generar y verificar | `servicios/ejercicios/generador.py` + `verificar.py` |
| 3 | Componentes conexas de un grafo (union-find) | `servicios/nivel/multi_datos.py` → `casi_duplicados` |
| 4 | Preparación y limpieza de datos | `servicios/nivel/datos.py`, `servicios/nivel/multi_datos.py` |
| 4 | Fuga de información y particiones | `datos.particionar`, `verificar_sin_fugas`, `particionar_ucefr` |
| 4 | Aprendizaje supervisado, modelos lineales | Regresión logística en `servicios/nivel/clasico.py` |
| 4 | Representación de texto: rasgos, TF-IDF, n-gramas de caracteres | `servicios/nivel/clasico.py`, `multi_clasico.extraer_rasgos`, `estimador.py` |
| 5 | Naïve Bayes, KNN, regresión logística | `servicios/nivel/multi_clasico.py` |
| 5 | Árboles y ensambles (gradient boosting) | `servicios/nivel/clasico.py`, `multi_clasico.py` |
| 5 | Línea base mayoritaria | Mismos archivos |
| 6 | Métricas: exactitud, ±1, F1 macro, QWK, matriz de confusión | `servicios/nivel/metricas.py` |
| 6 | Intervalos bootstrap y comparación pareada | `metricas.intervalo_bootstrap`, `diferencia_bootstrap` |
| 6 | Validación cruzada por grupos | `multi_clasico.validacion_cruzada` |
| 6 | Selección de modelo, sobreajuste | Notebooks, sección "Elección del modelo final" |
| 6 | Desbalance de clases | `transformer.pesos_por_clase`, tope por nivel en `multi_datos.limitar` |
| 7 | Redes neuronales, activaciones, softmax | `servicios/nivel/transformer.py` |
| 7 | Retropropagación, descenso del gradiente (AdamW), entropía cruzada | `transformer.entrenar` |
| 7 | Precisión mixta y recorte de gradiente | `transformer.entrenar` |
| 8 | Transfer learning y ajuste fino parcial | `transformer.congelar` |
| 8 | Regularización: dropout, weight decay, early stopping | `transformer.ConfigTransformer`, `entrenar` |
| 8 | Redes convolucionales | Primeras capas del codificador de Whisper (modelo preentrenado) |
| 9 | Clustering por similitud | `multi_datos.casi_duplicados` |
| 9 | Reducción de dimensionalidad (UMAP) | **No implementado** |
| 10 | Transformers y atención | XLM-R, RoBERTa, Whisper, Qwen3 |
| 10 | Codificador, decodificador, codificador-decodificador | XLM-R · Qwen3 · Whisper |
| 10 | LLM e ingeniería de prompts | `infraestructura/llm.py`, `prompts.py` |
| 10 | Salida estructurada y validación | `generador.extraer_json`, `parsear_tanda`, `dominio/contratos.py` |
| 10 | Agentes con herramientas | El generador verifica con spaCy, ERRANT y el clasificador |
| 10 | Cuantización | Qwen3 en 4 bits, `infraestructura/llm.py` |
| 10 | RAG | **No implementado** |
| 11 | IA generativa | Generación de ejercicios |
| 11 | Difusión, modelos de mundo | **No usados** |
| Transversal | Reconocimiento de voz | `servicios/voz/` |
| Transversal | Procesamiento de lenguaje natural | `dominio/idiomas.py`, `infraestructura/nlp.py`, ERRANT |
| Transversal | Ética, sesgos, privacidad, licencias | Avisos, borrado de audio, `.gitignore` |

---

## 13. Cómo ejecutarlo y probarlo

```powershell
# Toda la app (imprime el código de acceso y la URL; Ctrl+C detiene)
powershell -ExecutionPolicy Bypass -File scripts\levantar_local.ps1
#   -Falso               modelos falsos, arranca al instante
#   -WhisperModelo base  voz más rápida

# Web en tu PC y motor en Modal (GPU). El primero se ejecuta una sola vez y gasta créditos
powershell -ExecutionPolicy Bypass -File scripts\desplegar_modal.ps1
powershell -ExecutionPolicy Bypass -File scripts\levantar_local.ps1 -Modal

# Pruebas de Python
.venv\Scripts\python.exe -m pytest backend

# Frontend (dentro de frontend\)
npm test
npm run lint
npm run build
npm run tipos     # regenerar tipos si cambia la API
```

Última verificación: 409 pruebas de Python pasan (3 saltadas) y 48 del frontend.
Registros de la app local: `%TEMP%\gapwise-local`.

---

## 14. Cómo se construyó (agentes de Claude Code)

| Archivo en `.claude/` | Rol |
|---|---|
| `skills/levantar-requerimientos/` | Entrevista para definir la app (`/levantar-requerimientos`) |
| `agents/requirements-analyst.md` | Escribe los requisitos |
| `agents/webapp-architect.md` | Diseña arquitectura, API y plan |
| `agents/ui-designer.md` | Diseño visual y maquetas |
| `agents/backend-api.md` | Pasarela y motor |
| `agents/frontend-ui.md` | Interfaz React |
| `agents/qa-tester.md` | Pruebas (**aún no ejecutado**) |
| `agents/security-privacy-reviewer.md` | Revisión de seguridad (**aún no ejecutado**) |
| `hooks/revisar_python.py` | Avisa si un `.py` editado no compila |
| `settings.json` | Permisos |

```mermaid
flowchart LR
  A[Requisitos] --> B[Arquitectura] --> C[Backend y frontend] --> D[Diseño] --> E[QA y seguridad] --> F[Despliegue]
```

---

## 15. Pendientes y limitaciones

### Pendiente, en orden
1. Probar la app con `-Modal`, sobre todo la voz real y el móvil.
2. Guardar en git (incluye el modelo con Git LFS, que pide el profesor).
3. QA y revisión de seguridad.
4. Ensayo de la demo.

### Limitaciones para decir ante el jurado
- Estima el nivel de **un texto**, no de una persona.
- Baja mucho con fuentes que no vio.
- Whisper puede fallar con acentos y suele omitir muletillas.
- La práctica es solo en inglés y no diagnostica errores desde tu texto.
- Las respuestas válidas de cada ejercicio llegan al navegador: sirve para practicar, no para examinar.
- No debe usarse para becas, admisiones ni contratación.

---

## 16. Glosario

| Término | Significado |
|---|---|
| MCER | Escala de niveles de idioma, A1 a C2 |
| API | Forma en que dos programas se piden cosas |
| Frontend / backend | Lo que corre en el navegador / en el servidor |
| Pasarela / motor | API pública ligera / API privada con los modelos |
| Endpoint o ruta | Una dirección concreta de la API |
| Sondeo | Preguntar cada pocos segundos si un trabajo terminó |
| Pesos | Lo que el modelo aprendió; archivo de varios GB |
| Ajuste fino | Seguir entrenando un modelo ya preentrenado |
| Inferencia | Usar un modelo ya entrenado |
| Arranque en frío | Tiempo que tarda en encender un servidor apagado |
| Variable de entorno | Configuración que se pasa por fuera del código |
| QWK | Acuerdo entre niveles real y predicho |
| ERRANT | Herramienta que clasifica errores gramaticales |
