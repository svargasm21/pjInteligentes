"""Idiomas que maneja Gapwise: códigos, nombres, muletillas y detección del idioma de un texto.

Los códigos son ISO 639-1 y coinciden con los de Whisper. Los idiomas salen de lo que hay en
UniversalCEFR con datos suficientes (ver DOCUMENTACION_PROYECTO.md): inglés, español, alemán,
francés, portugués e italiano.
"""

from __future__ import annotations

import re
from collections import defaultdict

IDIOMAS: tuple[str, ...] = ("en", "es", "de", "fr", "pt", "it")

NOMBRES: dict[str, str] = {
    "en": "Inglés",
    "es": "Español",
    "de": "Alemán",
    "fr": "Francés",
    "pt": "Portugués",
    "it": "Italiano",
}

# Lo que se muestra en selectores (nombre -> código). "auto" deja que el sistema detecte.
OPCIONES_SELECTOR: dict[str, str] = {"Detectar automáticamente": "auto", **{v: k for k, v in NOMBRES.items()}}


def validar_idioma(codigo: str | None) -> str | None:
    """None o 'auto' -> None; un código válido -> el mismo código; otra cosa -> ValueError."""
    if codigo is None or str(codigo).lower() == "auto":
        return None
    c = str(codigo).lower().strip()
    if c in IDIOMAS:
        return c
    inverso = {v.lower(): k for k, v in NOMBRES.items()}
    if c in inverso:
        return inverso[c]
    raise ValueError(f"Idioma no soportado: {codigo!r}. Opciones: {', '.join(IDIOMAS)} o 'auto'")


# ---------------------------------------------------------------- Muletillas
# Solo sonidos de duda sin otro significado. Se descartan a propósito palabras que también
# son léxico normal ("like", "este", "é", "boh"...), porque contarlas inflaría el resultado.
MULETILLAS: dict[str, frozenset[str]] = {
    "en": frozenset({"um", "umm", "uh", "uhh", "uhm", "er", "erm", "err", "hmm", "hm", "mm", "mmm", "ah", "eh"}),
    "es": frozenset({"eh", "ehh", "eeh", "ehm", "mm", "mmm", "hmm", "hm", "mmh", "ah", "uh", "umm"}),
    "de": frozenset({"äh", "ähm", "ähh", "öh", "ehm", "hm", "hmm", "mh", "mhm", "mm", "mmm", "eh", "uh"}),
    "fr": frozenset({"euh", "euhh", "heu", "hum", "hmm", "hm", "mmh", "mm", "mmm", "eh", "ah", "uh"}),
    "pt": frozenset({"hum", "hmm", "hm", "ahn", "ãh", "hã", "ahm", "uhm", "uh", "eh", "ah", "mm", "mmm"}),
    "it": frozenset({"ehm", "eh", "ehh", "mmm", "mm", "hmm", "hm", "uhm", "uh", "ah", "ahm"}),
}
# Ojo: "um" (alemán: «um 8 Uhr»; portugués: «um dia»), "em" (portugués: «en») y "er" (alemán: «él»)
# son palabras normales en otros idiomas, por eso cada idioma tiene su propia lista.
TODAS_LAS_MULETILLAS: frozenset[str] = frozenset().union(*MULETILLAS.values())

# Frase inicial que, según la documentación de Whisper, lo anima a transcribir las dudas
# en lugar de omitirlas. Es una opción: su efecto hay que medirlo con grabaciones propias.
PROMPT_MULETILLAS: dict[str, str] = {
    "en": "Umm, let me think, like, hmm... okay, so, uh, here is what I think.",
    "es": "Eh... bueno, mmm, déjame pensar, eh... a ver, pues, ehm, esto es lo que pienso.",
    "de": "Ähm... also, hmm, lass mich überlegen, äh... na ja, ähm, das ist, was ich denke.",
    "fr": "Euh... alors, hum, laissez-moi réfléchir, euh... bon, ben, voilà ce que je pense.",
    "pt": "Hum... bem, então, deixa-me pensar, ahn... pois, hum, é isto que eu penso.",
    "it": "Ehm... allora, mmm, fammi pensare, eh... vediamo, ehm, ecco cosa penso.",
}

_NO_LETRA = re.compile(r"[^\w']", re.UNICODE)


def normalizar_palabra(texto: str) -> str:
    """Minúsculas y sin signos, conservando letras acentuadas (äh, ãh, é...)."""
    return _NO_LETRA.sub("", texto.lower().strip().strip("[]")).replace("_", "")


def es_muletilla_texto(texto: str, idioma: str | None = None) -> bool:
    conjunto = MULETILLAS.get(idioma) if idioma else None
    return normalizar_palabra(texto) in (conjunto if conjunto is not None else TODAS_LAS_MULETILLAS)


# ----------------------------------------------------------------- Detección
# Palabras funcionales frecuentes (artículos, preposiciones, pronombres, verbos auxiliares).
# Una palabra que está en varios idiomas cuenta menos (1 / nº de idiomas que la tienen).
_PALABRAS: dict[str, str] = {
    "en": "the and is are was were to of in that it for with as on at by this but not have has had i you he she we they "
          "my your his her our their me be been will would can could do does did from or an if so what which who when "
          "where there about just very don isn aren m re ve ll",
    "es": "el la los las un una unos unas de del y en que es son era fue por para con no se su sus mi mis tu tus yo tú "
          "él ella nosotros lo le les me te al como pero más muy este esta ese hay está están soy estoy tengo también "
          "porque cuando donde ayer hoy muy fui voy vamos mucho todo toda",
    "de": "der die das den dem des ein eine einen einem und ist sind war waren ich du er sie es wir ihr nicht mit von zu "
          "auf für im in an aus bei nach auch aber wie wenn dass weil mein meine dein sein haben hat hatte habe bin "
          "bist wird werden kann noch nur sehr schon oder gestern heute",
    "fr": "le la les un une des du de et est sont était je tu il elle nous vous ils elles ne pas que qui dans pour avec "
          "sur au aux ce cette ces mon ma mes ton son sa ses notre votre leur suis ai ont mais ou où très aussi plus "
          "comme par en y l d j qu n s hier aujourd",
    "pt": "o a os as um uma uns umas de do da dos das e em no na nos nas que é são era foi por para com não se seu sua "
          "seus suas meu minha meus minhas eu tu você ele ela nós eles elas ao como mas mais muito este esta isso isto "
          "há está estou tenho também porque quando onde já só sou ontem hoje",
    "it": "il lo la i gli le un uno una di del della dei delle e è sono era fu per con non si suo sua suoi mio mia miei "
          "io tu lui lei noi voi loro al alla come ma più molto questo questa ho hai ha abbiamo anche perché quando dove "
          "già solo che in su da nel nella sul c l ieri oggi",
}

_CONJUNTOS: dict[str, frozenset[str]] = {k: frozenset(v.split()) for k, v in _PALABRAS.items()}
_EN_VARIOS: dict[str, int] = defaultdict(int)
for _conj in _CONJUNTOS.values():
    for _p in _conj:
        _EN_VARIOS[_p] += 1

_PISTAS_LETRAS: dict[str, dict[str, float]] = {
    "ñ": {"es": 3.0},
    "¿": {"es": 2.0},
    "¡": {"es": 2.0},
    "ß": {"de": 3.0},
    "ä": {"de": 1.0},
    "ö": {"de": 1.0},
    "ü": {"de": 1.0},
    "ã": {"pt": 3.0},
    "õ": {"pt": 3.0},
    "ç": {"fr": 1.0, "pt": 1.0},
    "œ": {"fr": 3.0},
    "ê": {"fr": 0.5, "pt": 0.5},
}
_TOKEN = re.compile(r"[^\W\d_]+", re.UNICODE)


def puntajes_idioma(texto: str, candidatos=IDIOMAS) -> dict[str, float]:
    puntajes = {c: 0.0 for c in candidatos}
    minusculas = texto.lower()
    for token in _TOKEN.findall(minusculas):
        for c in candidatos:
            if token in _CONJUNTOS[c]:
                puntajes[c] += 1.0 / _EN_VARIOS[token]
    for letra, pesos in _PISTAS_LETRAS.items():
        k = minusculas.count(letra)
        if k:
            for c, w in pesos.items():
                if c in puntajes:
                    puntajes[c] += w * min(k, 3)
    return puntajes


def detectar_idioma(texto: str, candidatos=IDIOMAS, minimo: float = 1.5) -> tuple[str | None, float]:
    """Idioma más probable de un texto y su confianza (0-1), o (None, 0) si hay muy poca evidencia.

    Método simple y transparente: cuenta palabras funcionales de cada idioma. Con textos muy cortos
    (menos de unas 6 palabras) es poco fiable; para audio se usa mejor la detección de Whisper.
    """
    p = puntajes_idioma(texto, candidatos)
    total = sum(p.values())
    if total < minimo:
        return None, 0.0
    mejor = max(p, key=p.get)
    return mejor, p[mejor] / total
