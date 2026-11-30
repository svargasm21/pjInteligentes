"""Clasifica un texto con cualquier EstimadorNivel y muestra el resultado como pide la propuesta:
el nivel mas probable, sus vecinos y la probabilidad de cada nivel (no una falsa precision).

Uso desde la terminal (con el modelo descargado de Kaggle):

    python -m gapwise.nivel.clasificar --modelo modelos/clasificador_nivel "I went to the park yesterday."
    python -m gapwise.nivel.clasificar --modelo modelos/clasificador_nivel --archivo mi_texto.txt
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
    n_palabras = len(re.findall(r"[A-Za-z']+", texto))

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


def formatear(resultado: dict) -> str:
    lineas = [f"Nivel más probable: {resultado['nivel']}"]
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
    ap = argparse.ArgumentParser(description="Clasifica el nivel MCER (A1-C2) de un texto en inglés.")
    ap.add_argument("texto", nargs="?", help="el texto; si se omite, se usa --archivo o la entrada estándar")
    ap.add_argument("--archivo", help="archivo de texto (UTF-8) con el texto a clasificar")
    ap.add_argument("--modelo", default="modelos/clasificador_nivel", help="carpeta del modelo descargado de Kaggle")
    args = ap.parse_args(argv)

    if args.archivo:
        texto = open(args.archivo, encoding="utf-8").read()
    elif args.texto:
        texto = args.texto
    else:
        texto = sys.stdin.read()

    from gapwise.nivel.transformer import EstimadorTransformer

    estimador = EstimadorTransformer.cargar(args.modelo)
    print(formatear(clasificar_texto(estimador, texto)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
