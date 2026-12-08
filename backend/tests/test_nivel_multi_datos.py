import json

import pandas as pd
import pytest

from gapwise.servicios.nivel import datos, multi_datos as md


def _escribir(cache, dataset, filas):
    carpeta = cache / dataset
    carpeta.mkdir(parents=True)
    (carpeta / f"{dataset}.json").write_text(
        json.dumps([{"title": "na", "lang": "x", "cefr_level": n, "text": t} for t, n in filas]), encoding="utf-8"
    )


_VOCAB = [f"w{k}" for k in range(4000)]


def _textos(prefijo, niveles, por_nivel):
    """Textos sintéticos distintos entre sí (8 palabras al azar), para que no parezcan versiones de uno."""
    import random

    rng = random.Random(hash(prefijo) % 1000)
    return [(f"{prefijo} " + " ".join(rng.sample(_VOCAB, 8)), n) for n in niveles for _ in range(por_nivel)]


@pytest.fixture()
def cache(tmp_path):
    c = tmp_path / "universalcefr"
    _escribir(c, "caes_es", _textos("caes", ["A1", "A2", "B1"], 40) + [("none", "A1"), ("hola", "A2")])
    _escribir(c, "hablacultura_es", _textos("habla", ["B1", "B2"], 20) + [("texto sin nivel numerico claro", "B")])
    _escribir(c, "kwiqiz_es", _textos("kwiz", ["B1"], 5))
    _escribir(c, "merlin_de", _textos("merlin", ["A2", "B1"], 30))
    _escribir(c, "elg_cefr_de", _textos("elg", ["B1", "C1"], 15))
    return c


def test_normalizar_nivel():
    assert md.normalizar_nivel("b1+") == "B1" and md.normalizar_nivel(" C2 ") == "C2"
    assert md.normalizar_nivel("B") is None and md.normalizar_nivel("UNRATED") is None
    assert md.normalizar_nivel(None) is None and md.normalizar_nivel(float("nan")) is None


def test_filtrar_textos():
    df = pd.DataFrame({"text": ["none", "hola", "esto si vale", "  ", "NA"], "cefr_level_clean": ["A1"] * 5})
    assert md.filtrar_textos(df)["text"].tolist() == ["esto si vale"]


def test_limitar_por_nivel_y_fuente():
    df = pd.DataFrame({"source_name": ["s"] * 10 + ["t"] * 2, "cefr_level_clean": ["A1"] * 12, "text": range(12)})
    out = md.limitar(df, 4)
    assert (out.source_name == "s").sum() == 4 and (out.source_name == "t").sum() == 2
    assert md.limitar(df, None).shape == df.shape


def test_cargar_multilingue_sin_ingles(cache):
    df, informe = md.cargar_multilingue(idiomas=("es", "de"), cache=cache, max_por_nivel_fuente=25)
    assert set(df.lang) == {"es", "de"}
    # Filtrado: "none" y "hola" fuera; el nivel "B" suelto fuera.
    assert not df.text.isin(["none", "hola"]).any() and "B" not in set(df.cefr_level_clean)
    # Equilibrio: CAES tenía 40 por nivel y queda en 25.
    caes = df[df.source_name == "caes_es"]
    assert caes.groupby("cefr_level_clean").size().max() == 25
    # Externas: hablacultura (es) y elg (de) completas en test_externo; las demás fuentes no.
    ext = df[df.split == "test_externo"]
    assert set(ext.source_name) == {"hablacultura_es", "elg_cefr_de"}
    assert (df[df.source_name.isin(["hablacultura_es", "elg_cefr_de"])].split == "test_externo").all()
    assert set(df[~df.source_name.isin(ext.source_name)].split) == {"train", "validation", "test"}
    datos.verificar_sin_fugas(df)
    # CAES: 3 niveles x 15 de más = 45; MERLIN-de: 2 niveles x 5 de más = 10.
    assert informe["recortados_por_equilibrio"] == 55
    assert informe["por_idioma"] == {"es": int((df.lang == "es").sum()), "de": int((df.lang == "de").sum())}


def test_proporciones_aproximadas_en_caes(cache):
    df, _ = md.cargar_multilingue(idiomas=("es",), cache=cache, max_por_nivel_fuente=None)
    caes = df[df.source_name == "caes_es"]
    frac = caes.split.value_counts(normalize=True)
    assert 0.65 < frac["train"] < 0.75 and 0.10 < frac["validation"] < 0.20 and 0.10 < frac["test"] < 0.20


def test_reproducible(cache):
    a, _ = md.cargar_multilingue(idiomas=("es", "de"), cache=cache, max_por_nivel_fuente=25, semilla=3)
    b, _ = md.cargar_multilingue(idiomas=("es", "de"), cache=cache, max_por_nivel_fuente=25, semilla=3)
    assert a.split.tolist() == b.split.tolist() and a.text.tolist() == b.text.tolist()


def test_resumenes(cache):
    df, _ = md.cargar_multilingue(idiomas=("es", "de"), cache=cache)
    r = md.resumen_idioma_split(df)
    assert list(r.index) == ["es", "de"] and r.loc["es", "total"] == (df.lang == "es").sum()
    assert md.resumen_idioma_nivel(df).loc["de", "C1"] == 15


def test_cople2_esta_descartada():
    assert "cople2_pt" in md.DESCARTADAS
    assert all("cople2_pt" not in v for v in md.FUENTES_UCEFR.values())


@pytest.mark.datos
def test_datos_reales_si_estan_en_cache():
    from gapwise.infraestructura.entorno import ruta_cache

    cache = ruta_cache() / "universalcefr"
    if not (cache / "caes_es").exists():
        pytest.skip("UniversalCEFR no está en caché")
    df, inf = md.cargar_multilingue(idiomas=("es", "de", "fr", "pt", "it"), cache=cache)
    assert set(df.lang) == {"es", "de", "fr", "pt", "it"}
    assert df.groupby("lang").size().min() > 400


@pytest.mark.parametrize(
    "crudo, esperado",
    [
        ("Hola Carlos ! Cómo está tu vida ?", "Hola Carlos! Cómo está tu vida?"),
        ("¿ Hay algunas posibilidades ? ¡ Gracias !", "¿Hay algunas posibilidades? ¡Gracias!"),
        ("Gracias de_antemano . En_cuanto_a mí , soy", "Gracias de antemano. En cuanto a mí, soy"),
        ("I do n't think it 's true , is it ?", "I don't think it's true, is it?"),
        ("texto ( entre paréntesis ) normal", "texto (entre paréntesis) normal"),
        ("Ya está bien escrito, ¿no?", "Ya está bien escrito, ¿no?"),
        ("variable_1 y 3_4 no se tocan", "variable_1 y 3_4 no se tocan"),
    ],
)
def test_normalizar_texto(crudo, esperado):
    assert md.normalizar_texto(crudo) == esperado


def test_la_normalizacion_se_aplica_al_cargar(tmp_path):
    c = tmp_path / "universalcefr"
    _escribir(c, "kwiqiz_es", [("Hola amigo ! Qué tal estás hoy ?", "A1")] * 1 + _textos("kwiz", ["A2"], 5))
    df, _ = md.cargar_multilingue(idiomas=("es",), cache=c)
    assert "Hola amigo! Qué tal estás hoy?" in set(df.text)


# ---------------------------------------------------------- casi duplicados

ENSAYO = ("La semana pasada vi una película hecha en Italia. El título es Il Postino. Aunque no recuerdo los "
          "nombres de los actores, explicaré dos cosas importantes. El director nació en Inglaterra y el actor "
          "principal estaba enfermo durante el rodaje.")
VERSION = ("El director nació en Inglaterra. La semana pasada vi una película hecha en Italia. El título es Il "
           "Postino. Aunque no recuerdo los nombres de los actores, explicaré dos cosas importantes.")
OTRO = "Mi familia vive en Medellín y cada domingo cocinamos arepas con queso para todos los vecinos del barrio."


def _df_cd(filas):
    return pd.DataFrame([{"text": t, "cefr_level_clean": n, "source_name": s, "lang": "es"} for s, t, n in filas])


def test_colapsa_versiones_y_se_queda_con_la_mas_larga():
    df, inf = md.casi_duplicados(_df_cd([("caes_es", ENSAYO, "C1"), ("caes_es", VERSION, "C1"), ("caes_es", OTRO, "C1")]))
    assert inf["colapsados"] == 1 and set(df.text) == {ENSAYO, OTRO}


def test_versiones_con_niveles_distintos_se_descartan():
    df, inf = md.casi_duplicados(_df_cd([("caes_es", ENSAYO, "C1"), ("caes_es", VERSION, "B2"), ("caes_es", OTRO, "A2")]))
    assert inf["descartados_conflicto"] == 2 and df.text.tolist() == [OTRO]


def test_no_mezcla_fuentes():
    df, inf = md.casi_duplicados(_df_cd([("caes_es", ENSAYO, "C1"), ("kwiqiz_es", VERSION, "C1")]))
    assert inf["colapsados"] == 0 and len(df) == 2


def test_textos_parecidos_comparten_grupo_y_particion():
    parecido = ENSAYO.replace("Italia", "Francia").replace("enfermo", "cansado")
    filas = [("caes_es", ENSAYO, "B1"), ("caes_es", parecido + " Fue muy triste y me hizo llorar mucho.", "B1")]
    filas += [("caes_es", t, n) for t, n in _textos("caes", ["B1"], 30)]
    df, _ = md.casi_duplicados(_df_cd(filas), umbral_colapso=0.99, umbral_grupo=0.5)
    g = df.set_index("text")["grupo_similar"]
    assert g[ENSAYO] == g[parecido + " Fue muy triste y me hizo llorar mucho."]
    df["clave"] = df.text.map(datos.clave_texto)
    p = md.particionar_ucefr(df, externas={})
    s = p.set_index("text")["split"]
    assert s[ENSAYO] == s[parecido + " Fue muy triste y me hizo llorar mucho."]
    datos.verificar_sin_fugas(p)
