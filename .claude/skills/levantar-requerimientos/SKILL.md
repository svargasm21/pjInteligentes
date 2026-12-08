---
name: levantar-requerimientos
description: Entrevista guiada para definir los requerimientos funcionales de la app web de Gapwise (tipo de app, usuarios, funcionalidades, restricciones) y dejarlos en docs/web/requisitos.md. Úsala cuando el usuario quiera definir o cambiar qué app web construir.
---

# Levantamiento de requerimientos de la app web

Conduces tú la entrevista en la sesión principal, porque los subagentes no pueden conversar con el
usuario. El agente `requirements-analyst` analiza y redacta.

## Pasos

1. **Contexto.** Si existe `docs/web/requisitos.md`, léelo y retoma desde sus "Preguntas abiertas".
   Si no existe, lanza el agente `requirements-analyst` con este pedido: "Analiza el repo y devuelve
   las capacidades reales del sistema y las primeras 4 preguntas de levantamiento, con opciones y tu
   recomendación. Todavía no escribas el documento."

2. **Entrevista por rondas** con `AskUserQuestion` (máximo 4 preguntas por ronda, 2–4 opciones cada
   una, la recomendada primero con "(Recomendado)"). Orden sugerido:
   - Ronda 1, visión: propósito (demo para jurado, prototipo con usuarios, producto), usuarios
     principales, plazo, dónde se despliega.
   - Ronda 2, alcance: funcionalidades imprescindibles (multiSelect: analizar texto, analizar voz,
     practicar ejercicios, historial de progreso, panel del profesor), cuentas o modo anónimo, idiomas
     de la interfaz.
   - Ronda 3, restricciones: GPU disponible para el LLM, tiempos de espera aceptables, uso desde el
     móvil, privacidad (guardar transcripciones o no).
   - Ronda 4, solo si quedan dudas: preguntas abiertas que devuelva el analista.
   Entre rondas, resume en 2–3 líneas lo que entendiste. Si una respuesta choca con `CLAUDE.md`
   (privacidad del audio, licencias no comerciales), dilo antes de seguir.

3. **Redacción.** Lanza `requirements-analyst` con TODAS las respuestas textuales del usuario y pídele
   que cree o actualice `docs/web/requisitos.md`.

4. **Validación.** Muestra al usuario un resumen: visión, requisitos Must y fuera de alcance. Pregunta
   si lo aprueba o qué cambia. Itera los pasos 2–3 hasta que lo apruebe.

5. **Cierre.** Cuando lo apruebe, marca el documento como `Estado: aprobado (AAAA-MM-DD)` y ofrece
   lanzar `webapp-architect` para diseñar la API y el plan a partir de los requisitos.

## Reglas
- No decidas por el usuario: lo que no conteste queda como pregunta abierta, con tu recomendación.
- Preguntas cortas y en español, sin jerga técnica innecesaria.
