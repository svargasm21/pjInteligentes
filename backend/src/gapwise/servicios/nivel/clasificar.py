"""Clasifica un texto con cualquier EstimadorNivel y muestra el resultado como pide la propuesta:
el nivel mas probable, sus vecinos y la probabilidad de cada nivel (no una falsa precision).

Uso desde la terminal (con el modelo descargado de Kaggle):

    python -m gapwise.servicios.nivel.clasificar --modelo modelos/clasificador_nivel "I went to the park yesterday."
    python -m gapwise.servicios.nivel.clasificar --modelo modelos/clasificador_nivel --archivo mi_texto.txt
"""

from __future__ import annotations

import argparse
import re
import sys

import numpy as np

from gapwise import NIVELES

PALABRAS_MIN_CONFIABLE = 30
PALABRAS_MAX_ANALIZADAS = 380  # ~512 tokens de roberta; lo que sigue se recorta


def clasificar_texto(estimador, texto: str, umbral_vecino: float = 0.15) -> dict:
    """Devuelve nivel, vecinos plausibles, probabilidades por nivel y avisos."""
    texto = texto.strip()
    if not texto:
        raise ValueError("El texto está vacío")
    probs = np.asarray(estimador.probabilidades([texto])[0], dtype=float)
    orden = int(probs.argmax())
    vecinos = [NIVELES[i] for i in (orden - 1, orden + 1) if 0 <= i < len(NIVELES) and probs[i] >= umbral_vecino]
    n_palabras = len(re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)?", texto))  # cuenta bien "está", "größer"

    avisos = []
    if n_palabras < PALABRAS_MIN_CONFIABLE:
        avisos.append(
            f"El texto tiene solo {n_palabras} palabras. El modelo se entrenó sobre todo con textos más largos "
            f"(de 100 a 600 palabras): con textos cortos el resultado es poco fiable."
        )
    if n_palabras > PALABRAS_MAX_ANALIZADAS:
        avisos.append("El texto es largo: el modelo solo lee los primeros 512 tokens (unas 380 palabras).")
    if probs.max() < 0.40:
        avisos.append("El modelo está poco seguro: las probabilidades están repartidas entre varios niveles.")

    return {
        "nivel": NIVELES[orden],
        "vecinos": vecinos,
        "probabilidades": {n: float(p) for n, p in zip(NIVELES, probs)},
        "nivel_esperado": float(probs @ np.arange(len(NIVELES))),
        "palabras": n_palabras,
        "avisos": avisos,
    }


# Niveles que tuvo cada idioma en el entrenamiento multilingüe (ver multi_datos.resumen_idioma_nivel).
# Italiano solo tiene 2 textos B2 y ninguno C1/C2; español y portugués no tienen C2.
NIVELES_ENTRENADOS: dict[str, tuple[str, ...]] = {
    "en": ("A1", "A2", "B1", "B2", "C1", "C2"),
    "es": ("A1", "A2", "B1", "B2", "C1"),
    "de": ("A1", "A2", "B1", "B2", "C1", "C2"),
    "fr": ("A1", "A2", "B1", "B2", "C1", "C2"),
    "pt": ("A1", "A2", "B1", "B2", "C1"),
    "it": ("A1", "A2", "B1"),
}
POCOS_DATOS = {"pt": 481, "it": 806}  # textos de entrenamiento + validación + test


def clasificar_multilingue(estimador, texto: str, idioma: str | None = None, umbral_vecino: float = 0.15) -> dict:
    """Como `clasificar_texto`, pero normaliza el texto y maneja el idioma.

    - `idioma`: código ("es"), nombre ("Español"), o None/"auto" para detectarlo.
    - Si el modelo declara sus idiomas (`estimador.idiomas`) y el texto está en otro, lanza ValueError:
      un modelo que no vio un idioma da un nivel sin sentido.
    """
    from gapwise.dominio.idiomas import NOMBRES, detectar_idioma, validar_idioma
    from gapwise.servicios.nivel.multi_datos import normalizar_texto

    texto_n = normalizar_texto(texto)
    elegido = validar_idioma(idioma)
    detectado, confianza = detectar_idioma(texto_n)
    avisos = []
    if elegido and detectado and detectado != elegido and confianza >= 0.6:
        avisos.append(f"Elegiste {NOMBRES[elegido]}, pero el texto parece estar en {NOMBRES[detectado]}.")
    if not elegido and not detectado:
        avisos.append("No pude reconocer el idioma del texto (es muy corto o no es un idioma soportado).")
    final = elegido or detectado

    soportados = getattr(estimador, "idiomas", None)
    if soportados and final and final not in soportados:
        raise ValueError(
            f"Este modelo se entrenó con {', '.join(NOMBRES.get(i, i) for i in soportados)}; "
            f"no puede estimar el nivel de un texto en {NOMBRES.get(final, final)}."
        )

    r = clasificar_texto(estimador, texto_n, umbral_vecino)
    if final in NIVELES_ENTRENADOS:
        faltan = [n for n in NIVELES if n not in NIVELES_ENTRENADOS[final]]
        if faltan:
            avisos.append(
                f"En {NOMBRES[final].lower()} el entrenamiento no tuvo textos de nivel {', '.join(faltan)}: "
                f"un texto de ese nivel saldrá como {NIVELES_ENTRENADOS[final][-1]} o con poca seguridad."
            )
    if final in POCOS_DATOS:
        avisos.append(f"En {NOMBRES[final].lower()} hay pocos datos ({POCOS_DATOS[final]} textos): el resultado es orientativo.")
    r.update({"idioma": final, "idioma_detectado": detectado, "confianza_idioma": round(confianza, 3)})
    r["avisos"] = avisos + r["avisos"]
    return r


def formatear(resultado: dict) -> str:
    lineas = []
    if resultado.get("idioma"):
        from gapwise.dominio.idiomas import NOMBRES

        lineas.append(f"Idioma: {NOMBRES.get(resultado['idioma'], resultado['idioma'])}")
    lineas.append(f"Nivel más probable: {resultado['nivel']}")
    if resultado["vecinos"]:
        lineas.append(f"También plausible: {', '.join(resultado['vecinos'])}")
    lineas.append(f"({resultado['palabras']} palabras)")
    lineas.append("")
    for nivel, p in resultado["probabilidades"].items():
        barra = "#" * int(round(p * 40))
        marca = " <--" if nivel == resultado["nivel"] else ""
        lineas.append(f"  {nivel}  {100 * p:5.1f}%  {barra}{marca}")
    for aviso in resultado["avisos"]:
        lineas += ["", f"Aviso: {aviso}"]
    lineas += ["", "Es una estimación del nivel del texto, no certifica el nivel de una persona."]
    return "\n".join(lineas)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Clasifica el nivel MCER (A1-C2) de un texto.")
    ap.add_argument("texto", nargs="?", help="el texto; si se omite, se usa --archivo o la entrada estándar")
    ap.add_argument("--archivo", help="archivo de texto (UTF-8) con el texto a clasificar")
    ap.add_argument("--modelo", default="modelos/clasificador_nivel", help="carpeta del modelo descargado de Kaggle")
    ap.add_argument("--idioma", default="auto", help="en, es, de, fr, pt, it o auto (detectar)")
    args = ap.parse_args(argv)

    if args.archivo:
        texto = open(args.archivo, encoding="utf-8").read()
    elif args.texto:
        texto = args.texto
    else:
        texto = sys.stdin.read()

    from gapwise.servicios.nivel.transformer import EstimadorTransformer

    estimador = EstimadorTransformer.cargar(args.modelo)
    try:
        print(formatear(clasificar_multilingue(estimador, texto, idioma=args.idioma)))
    except ValueError as e:
        print(f"Error: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
