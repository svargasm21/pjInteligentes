"""Práctica "de ejemplos" para desarrollo local sin GPU (`GAPWISE_LLM=ejemplos`).

NO es el LLM: usa los ejercicios escritos a mano de `ejercicios/prompts.py` (`EJEMPLOS`), filtrados por
las categorías pedidas. `metadatos.modelo` es siempre `ejemplos-desarrollo` y `metadatos.errores` lo
advierte, para que la interfaz lo muestre como aviso. Solo se permite con `GAPWISE_ENTORNO=desarrollo`.
"""

from __future__ import annotations

import time

from gapwise.dominio.contratos import Ejercicio, MetadatosPractica, PerfilDebilidades, Practica
from gapwise.servicios.ejercicios.prompts import EJEMPLOS

NOMBRE = "ejemplos-desarrollo"
AVISO = "Ejercicios de ejemplo escritos a mano (modo desarrollo): no los generó el modelo de lenguaje."


def practica_de_ejemplos(perfil: PerfilDebilidades, modo: str = "personalizado") -> Practica:
    inicio = time.time()
    ejercicios: list[Ejercicio] = []
    errores = [AVISO]
    for d in perfil.debilidades:
        modelos = EJEMPLOS.get(d.categoria)
        if not modelos:
            errores.append(f"{d.categoria}: no hay ejercicios de ejemplo para esta categoría.")
            continue
        for ej in modelos:
            ejercicios.append(Ejercicio(id=f"e{len(ejercicios) + 1}", debilidad=d.categoria, **ej))
    return Practica(
        perfil_id=perfil.id,
        nivel=perfil.nivel_estimado,
        ejercicios=ejercicios,
        metadatos=MetadatosPractica(
            modelo=NOMBRE,
            modo=modo,  # type: ignore[arg-type]
            llamadas_llm=0,
            segundos=round(time.time() - inicio, 2),
            errores=errores,
        ),
    )
