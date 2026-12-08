"""Datos multilingües del clasificador de nivel: inglés + español, alemán, francés, portugués, italiano.

Fuentes: el CSV del compañero para inglés (ya limpio y con su partición) y los datasets de
UniversalCEFR en Hugging Face para el resto. Qué se usa y qué no sale de revisar los datos reales:

- Español: CAES (ensayos de aprendices, ~20.000 textos únicos, domina todo), HablaCultura y Kwiziq.
- Alemán: MERLIN y ELG. Francés: ReadMe++ (oraciones sueltas) y Kwiziq (textos). Italiano: MERLIN.
- Portugués: solo PEAPL2. COPLE2 se DESCARTA: etiqueta solo A, B o C y UniversalCEFR duplicó cada
  texto con los dos niveles posibles (A1 y A2, etc.), así que no hay forma de saber el correcto.
- Un nivel suelto como "B" (sin número) se descarta.

Reglas contra fugas (igual que en inglés, ver `datos.py`):
1. Duplicados exactos: una sola copia; si las copias tienen niveles distintos se descartan todas.
2. Casi duplicados (`casi_duplicados`): CAES trae varias versiones del mismo ensayo. Se deja una
   versión por ensayo y los textos parecidos se agrupan para que caigan en la misma partición.
3. Test externo: una fuente completa se deja fuera del entrenamiento donde hay una segunda fuente
   independiente de tamaño suficiente (EXTERNAS). Francés, portugués e italiano no la tienen.
4. El resto se parte 70/15/15 por grupo, estratificado por fuente y nivel.
5. Ninguna fuente nueva trae identificador de autor, así que no se puede partir por autor
   (límite conocido; en inglés FCE sí se parte por candidato). Los grupos de similitud cubren el
   caso de versiones del mismo texto, no el de dos textos distintos de la misma persona.

Formato: todos los textos pasan por `normalizar_texto` (CAES e ICLE vienen pre-tokenizados).

Equilibrio: CAES tendría más de la mitad de todos los textos, así que se limita cada combinación
(fuente, nivel) a `max_por_nivel_fuente` textos. Solo afecta a CAES.
"""

from __future__ import annotations

import pathlib
import re
import unicodedata
import warnings

import numpy as np
import pandas as pd

from gapwise import NIVELES
from gapwise.dominio.idiomas import IDIOMAS
from gapwise.servicios.nivel import datos

FUENTES_UCEFR: dict[str, tuple[str, ...]] = {
    "es": ("caes_es", "hablacultura_es", "kwiqiz_es"),
    "de": ("merlin_de", "elg_cefr_de"),
    "fr": ("readme_fr", "kwiqiz_fr"),
    "pt": ("peapl2_pt",),
    "it": ("merlin_it",),
}
DESCARTADAS: dict[str, str] = {
    "cople2_pt": "etiqueta solo A/B/C; UniversalCEFR duplicó cada texto con dos niveles posibles",
}
# idioma -> fuente que queda completa fuera del entrenamiento
EXTERNAS: dict[str, str] = {"en": "icle500_en", "es": "hablacultura_es", "de": "elg_cefr_de"}

PALABRAS_MINIMAS = 3
PLACEHOLDERS = {"none", "na", "n/a", "nan", "null", "-"}


# ------------------------------------------------------------------- Lectura


def leer_json(ruta: pathlib.Path) -> pd.DataFrame:
    try:
        return pd.read_json(ruta)
    except ValueError:
        return pd.read_json(ruta, lines=True)


def archivo_dataset(dataset: str, cache: pathlib.Path) -> pathlib.Path:
    """Ruta del JSON de un dataset de UniversalCEFR; lo descarga si no está en caché."""
    carpeta = cache / dataset
    existentes = sorted(carpeta.glob("*.json"))
    if existentes:
        return existentes[0]
    from huggingface_hub import hf_hub_download, list_repo_files

    repo = f"UniversalCEFR/{dataset}"
    archivos = [f for f in list_repo_files(repo, repo_type="dataset") if f.endswith(".json")]
    if not archivos:
        raise FileNotFoundError(f"{repo} no tiene archivos .json")
    return pathlib.Path(hf_hub_download(repo, archivos[0], repo_type="dataset", local_dir=carpeta))


def normalizar_nivel(valor) -> str | None:
    """'B1+' -> 'B1'; 'B', 'NA', 'EMPTY', 'UNRATED'... -> None."""
    if valor is None or (isinstance(valor, float) and np.isnan(valor)):
        return None
    n = str(valor).strip().upper().replace("+", "")
    return n if n in NIVELES else None


_GUION_BAJO = re.compile(r"(?<=[^\W\d_])_(?=[^\W\d_])")
_ESPACIO_ANTES = re.compile(r"[ \t]+([,.;:!?…%)\]}»])")
_ESPACIO_DESPUES = re.compile(r"([¿¡(\[{«])[ \t]+")
_CONTRACCION_EN = re.compile(r"(\w)[ \t]+(n't|'s|'re|'ve|'ll|'d|'m)\b", re.IGNORECASE)


def normalizar_texto(texto: str) -> str:
    """Deshace la pre-tokenización de algunos corpus para que todas las fuentes se vean igual.

    CAES (español) trae espacio antes de cada signo ("hombre ! Cómo está ?") y une expresiones con
    guion bajo ("de_antemano"); ICLE (inglés) también separa la puntuación. Si no se corrige, el modelo
    puede reconocer la fuente por ese formato en lugar del nivel, y un usuario real escribe texto normal.
    Se aplica igual al entrenar y al clasificar.
    """
    t = unicodedata.normalize("NFC", str(texto))
    t = _GUION_BAJO.sub(" ", t)
    t = _ESPACIO_ANTES.sub(r"\1", t)
    t = _ESPACIO_DESPUES.sub(r"\1", t)
    t = _CONTRACCION_EN.sub(r"\1\2", t)
    t = re.sub(r"[ \t]+", " ", t)
    return t.strip()


def leer_fuente(ruta: pathlib.Path, dataset: str, idioma: str) -> pd.DataFrame:
    df = leer_json(ruta)
    return pd.DataFrame(
        {
            "text": df["text"].astype(str).map(normalizar_texto),
            "cefr_level_clean": df["cefr_level"].map(normalizar_nivel),
            "source_name": dataset,
            "lang": idioma,
        }
    )


def filtrar_textos(df: pd.DataFrame) -> pd.DataFrame:
    """Quita textos vacíos, marcadores de relleno ("none") y textos de menos de 3 palabras."""
    texto = df["text"].astype(str).str.strip()
    palabras = texto.str.split().str.len()
    return df[(palabras >= PALABRAS_MINIMAS) & ~texto.str.lower().isin(PLACEHOLDERS)]


# ------------------------------------------------------------ Casi duplicados


def _componentes(n: int, pares: list[tuple[int, int]]) -> np.ndarray:
    """Union-find: etiqueta de componente conexa para cada uno de los n elementos."""
    padre = np.arange(n)

    def raiz(i):
        while padre[i] != i:
            padre[i] = padre[padre[i]]
            i = padre[i]
        return i

    for a, b in pares:
        ra, rb = raiz(a), raiz(b)
        if ra != rb:
            padre[max(ra, rb)] = min(ra, rb)
    return np.array([raiz(i) for i in range(n)])


def _pares_similares(textos: list[str], umbral: float) -> list[tuple[int, int]]:
    """Pares (i, j) con similitud coseno >= umbral sobre TF-IDF de palabras (1-2 gramas)."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.neighbors import NearestNeighbors

    if len(textos) < 2:
        return []
    X = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True).fit_transform(textos)
    nn = NearestNeighbors(radius=1 - umbral, metric="cosine").fit(X)
    pares = []
    for i, vecinos in enumerate(nn.radius_neighbors(X, return_distance=False)):
        pares += [(i, int(j)) for j in vecinos if j > i]
    return pares


def casi_duplicados(
    df: pd.DataFrame, umbral_colapso: float = 0.8, umbral_grupo: float = 0.5
) -> tuple[pd.DataFrame, dict]:
    """Colapsa versiones del mismo texto y agrupa textos parecidos, dentro de cada fuente.

    Problema que resuelve: CAES (español) en UniversalCEFR trae varias versiones del mismo ensayo
    (oraciones reordenadas, con o sin el primer párrafo). Sin esto, el 59 % de los textos de test de
    CAES tenía en train una versión casi idéntica (coseno > 0,8) y el modelo reconocía el ensayo, no el
    nivel. En las demás fuentes la similitud mediana con el vecino más cercano es 0,10-0,19.

    1. Colapso (coseno >= 0,8): de cada grupo de versiones queda la más larga (la más completa). Si
       las versiones tienen niveles distintos se descartan todas, como con los duplicados exactos.
    2. Grupo (coseno >= 0,5): los textos parecidos que quedan comparten `grupo_similar` y van a la
       misma partición (como las dos respuestas de un candidato en FCE).
    """
    df = df.copy()
    informe = {"colapsados": 0, "descartados_conflicto": 0, "grupos_de_mas_de_uno": 0}
    conservar = np.ones(len(df), dtype=bool)
    posiciones = {idx: k for k, idx in enumerate(df.index)}

    for _, bloque in df.groupby("source_name", sort=True):
        textos = bloque["text"].tolist()
        comp = _componentes(len(textos), _pares_similares(textos, umbral_colapso))
        niveles = bloque["cefr_level_clean"].to_numpy()
        largos = bloque["text"].str.len().to_numpy()
        for c in np.unique(comp):
            miembros = np.flatnonzero(comp == c)
            if len(miembros) == 1:
                continue
            filas = [posiciones[bloque.index[m]] for m in miembros]
            if len(set(niveles[miembros])) > 1:
                conservar[filas] = False
                informe["descartados_conflicto"] += len(miembros)
                continue
            mejor = miembros[np.argmax(largos[miembros])]
            for m in miembros:
                if m != mejor:
                    conservar[posiciones[bloque.index[m]]] = False
                    informe["colapsados"] += 1
    df = df[conservar].copy()

    df["grupo_similar"] = None
    for fuente, bloque in df.groupby("source_name", sort=True):
        comp = _componentes(len(bloque), _pares_similares(bloque["text"].tolist(), umbral_grupo))
        df.loc[bloque.index, "grupo_similar"] = [f"{fuente}-g{c}" for c in comp]
        tamanos = pd.Series(comp).value_counts()
        informe["grupos_de_mas_de_uno"] += int((tamanos > 1).sum())
    return df, informe


def limitar(df: pd.DataFrame, maximo: int | None, semilla: int = 42) -> pd.DataFrame:
    """Como mucho `maximo` textos por (fuente, nivel), elegidos al azar con semilla fija."""
    if not maximo:
        return df
    partes = []
    for _, g in df.groupby(["source_name", "cefr_level_clean"], sort=True):
        partes.append(g if len(g) <= maximo else g.sample(maximo, random_state=semilla))
    return pd.concat(partes).sort_index()


# ----------------------------------------------------------------- Partición


def particionar_ucefr(
    df: pd.DataFrame,
    externas: dict[str, str] = EXTERNAS,
    proporciones: tuple[float, float, float] = (0.70, 0.15, 0.15),
    semilla: int = 42,
) -> pd.DataFrame:
    """Agrega `split` y `grupo` a las fuentes de UniversalCEFR (ya limpias, con columna `clave`)."""
    import hashlib

    df = df.copy()
    df["split"] = None
    if "grupo_similar" in df and df["grupo_similar"].notna().all():
        df["grupo"] = df["grupo_similar"]
    else:
        df["grupo"] = df["clave"].map(lambda c: "t-" + hashlib.md5(c.encode()).hexdigest()[:12])
    for idioma, fuente in externas.items():
        df.loc[(df["lang"] == idioma) & (df["source_name"] == fuente), "split"] = "test_externo"
    rng = np.random.default_rng(semilla)
    pendientes = df[df["split"].isna()]
    # Se reparten GRUPOS, no textos: cada grupo va entero a una partición. El grupo se estratifica por
    # fuente y por su nivel más frecuente; casi todos los grupos tienen un solo texto.
    nivel_grupo = pendientes.groupby("grupo")["cefr_level_clean"].agg(lambda s: s.mode().iloc[0])
    fuente_grupo = pendientes.groupby("grupo")["source_name"].first()
    grupos = pd.DataFrame({"nivel": nivel_grupo, "fuente": fuente_grupo})
    asignacion: dict[str, str] = {}
    for _, bloque in grupos.groupby(["fuente", "nivel"], sort=True):
        etiquetas = datos._asignar_estratificado(bloque.index.to_numpy(), proporciones, rng)
        asignacion.update(zip(bloque.index, etiquetas))
    df.loc[pendientes.index, "split"] = pendientes["grupo"].map(asignacion)
    return df


# ------------------------------------------------------------------- Conjunto


def cargar_multilingue(
    idiomas=IDIOMAS,
    cache: pathlib.Path | None = None,
    ruta_csv: pathlib.Path | None = None,
    max_por_nivel_fuente: int | None = 1500,
    semilla: int = 42,
    externas: dict[str, str] = EXTERNAS,
) -> tuple[pd.DataFrame, dict]:
    """Devuelve (df, informe). Columnas: text, cefr_level_clean, source_name, lang, split, grupo, clave."""
    from gapwise.infraestructura.entorno import ruta_cache

    cache = cache or ruta_cache() / "universalcefr"
    informe: dict = {"idiomas": list(idiomas), "descartadas": DESCARTADAS, "por_idioma": {}}

    bloques = []
    for idioma in idiomas:
        for dataset in FUENTES_UCEFR.get(idioma, ()):
            bloques.append(leer_fuente(archivo_dataset(dataset, cache), dataset, idioma))
    otros = pd.concat(bloques, ignore_index=True) if bloques else pd.DataFrame(
        columns=["text", "cefr_level_clean", "source_name", "lang"]
    )
    informe["filas_ucefr_crudas"] = len(otros)
    otros = filtrar_textos(otros)
    otros, limpieza = datos.limpiar(otros)
    informe["limpieza_ucefr"] = limpieza
    otros, informe["casi_duplicados"] = casi_duplicados(otros)
    antes_cap = len(otros)
    otros = limitar(otros, max_por_nivel_fuente, semilla).reset_index(drop=True)
    informe["recortados_por_equilibrio"] = antes_cap - len(otros)
    otros = particionar_ucefr(otros, {k: v for k, v in externas.items() if k != "en"}, semilla=semilla)

    partes = [otros]
    if "en" in idiomas:
        try:
            ingles, inf_en = datos.preparar(ruta_csv)
        except FileNotFoundError:
            warnings.warn("No encontré el CSV del inglés (dataframe_CEFR_consolidated.csv); se sigue sin inglés.")
        else:
            ingles = ingles[["text", "cefr_level_clean", "source_name", "split", "grupo", "clave"]].copy()
            # Misma normalización que el resto (ICLE viene con la puntuación separada).
            ingles["text"] = ingles["text"].map(normalizar_texto)
            ingles["lang"] = "en"
            partes.append(ingles)
            informe["limpieza_en"] = inf_en

    df = pd.concat(partes, ignore_index=True)
    # La misma clave en dos idiomas distintos casi no ocurre; igual se verifica.
    datos.verificar_sin_fugas(df)
    df = df[["text", "cefr_level_clean", "source_name", "lang", "split", "grupo", "clave"]]
    for idioma in df["lang"].unique():
        informe["por_idioma"][idioma] = int((df["lang"] == idioma).sum())
    return df.reset_index(drop=True), informe


# -------------------------------------------------------------------- Resúmenes


def resumen_idioma_split(df: pd.DataFrame) -> pd.DataFrame:
    """Textos por idioma y partición, con el total."""
    t = pd.crosstab(df["lang"], df["split"]).reindex(columns=list(datos.SPLITS), fill_value=0)
    t["total"] = t.sum(axis=1)
    return t.reindex([i for i in IDIOMAS if i in t.index])


def resumen_idioma_nivel(df: pd.DataFrame) -> pd.DataFrame:
    """Textos por idioma y nivel."""
    t = pd.crosstab(df["lang"], df["cefr_level_clean"]).reindex(columns=list(NIVELES), fill_value=0)
    return t.reindex([i for i in IDIOMAS if i in t.index])
