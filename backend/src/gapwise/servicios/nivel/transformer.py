"""Clasificador de nivel con un transformer preentrenado y ajuste fino parcial (semanas 7, 8, 10).

Decisiones (pensadas para una T4 de Kaggle o Colab):
- Modelo base `roberta-base` (125 M parámetros). Entrena estable en float16 en la T4 y es
  un estándar fuerte para clasificar textos en inglés. Se puede cambiar en la configuración.
- Ajuste fino parcial: se congelan los embeddings y las primeras 6 de 12 capas; se ajustan las
  6 capas superiores y la cabeza de clasificación. Es lo que dice la propuesta ("la última capa
  y parte de las demás"), entrena más rápido y regulariza, porque hay pocos datos de aprendices.
- Pérdida: entropía cruzada con pesos por clase (inversa de la raíz de la frecuencia) para que
  A1 y C2, que tienen pocos textos, no queden ignorados.
- Regularización: weight decay, dropout del modelo, warmup + decaimiento lineal, recorte de
  gradiente y early stopping con paciencia 2 sobre el QWK de validation.
- Eficiencia: precisión mixta float16 (la T4 no tiene bfloat16), relleno dinámico y lotes
  agrupados por longitud (muchos textos son oraciones cortas), máximo 512 tokens.

Validation solo se usa para elegir la mejor época; test se mide una sola vez al final.
"""

from __future__ import annotations

import json
import math
import pathlib
import random
import time
from dataclasses import asdict, dataclass, field
from typing import Callable, Sequence

import numpy as np

from gapwise import NIVELES

ARCHIVO_CONFIG = "gapwise_config.json"


@dataclass
class ConfigTransformer:
    modelo_base: str = "roberta-base"
    max_len: int = 512
    batch: int = 16
    batch_eval: int = 64
    epocas: int = 6
    lr: float = 3e-5
    lr_cabeza: float = 1e-4
    weight_decay: float = 0.01
    warmup: float = 0.1
    capas_congeladas: int = 6
    congelar_embeddings: bool = True
    paciencia: int = 2
    fp16: bool = True
    pesos_clase: bool = True
    semilla: int = 42


def config_multilingue(**cambios) -> ConfigTransformer:
    """Configuración para el clasificador multilingüe (en, es, de, fr, pt, it).

    `xlm-roberta-base` (278 M parámetros, 192 M de ellos en los embeddings de su vocabulario de 250.000
    piezas) se preentrenó con 100 idiomas. Tiene la misma arquitectura que roberta-base, así que se ajusta
    igual: embeddings y 6 de 12 capas congeladas (quedan ~43 M parámetros entrenables). XLM-R es algo más
    sensible a la tasa de aprendizaje en float16, por eso se usa un lr un poco menor (2e-5 en vez de 3e-5).
    """
    base = dict(modelo_base="xlm-roberta-base", lr=2e-5, lr_cabeza=1e-4, epocas=6, paciencia=2, batch=16)
    base.update(cambios)
    return ConfigTransformer(**base)


@dataclass
class Historial:
    epocas: list[dict] = field(default_factory=list)
    mejor_epoca: int | None = None
    mejor_qwk_validation: float | None = None
    segundos: float = 0.0
    parametros_entrenables: int = 0
    parametros_totales: int = 0


# ------------------------------------------------------------------ utilidades


def fijar_semilla(semilla: int) -> None:
    import torch

    random.seed(semilla)
    np.random.seed(semilla)
    torch.manual_seed(semilla)
    torch.cuda.manual_seed_all(semilla)


def _capas_encoder(modelo):
    """Lista de capas del encoder para BERT/RoBERTa/DeBERTa/ModernBERT/DistilBERT."""
    base = modelo.base_model
    for ruta in ("encoder.layer", "layers", "transformer.layer", "encoder.layers"):
        obj = base
        try:
            for parte in ruta.split("."):
                obj = getattr(obj, parte)
            return list(obj)
        except AttributeError:
            continue
    raise ValueError(f"No sé encontrar las capas de {type(base).__name__}")


def congelar(modelo, capas_congeladas: int, congelar_embeddings: bool = True) -> tuple[int, int]:
    """Congela embeddings y las primeras `capas_congeladas` capas. Devuelve (entrenables, totales)."""
    base = modelo.base_model
    if congelar_embeddings:
        emb = getattr(base, "embeddings", None)
        if emb is not None:
            for p in emb.parameters():
                p.requires_grad = False
    for capa in _capas_encoder(modelo)[:capas_congeladas]:
        for p in capa.parameters():
            p.requires_grad = False
    entrenables = sum(p.numel() for p in modelo.parameters() if p.requires_grad)
    totales = sum(p.numel() for p in modelo.parameters())
    return entrenables, totales


def pesos_por_clase(y: np.ndarray, n_clases: int = len(NIVELES)) -> np.ndarray:
    """Inversa de la raíz de la frecuencia, normalizada a media 1 sobre las clases presentes."""
    conteo = np.bincount(y, minlength=n_clases).astype(float)
    pesos = np.zeros(n_clases)
    presentes = conteo > 0
    pesos[presentes] = 1 / np.sqrt(conteo[presentes])
    pesos[presentes] /= pesos[presentes].mean()
    return pesos


def lotes_por_longitud(longitudes: Sequence[int], batch: int, rng: random.Random, factor: int = 50) -> list[list[int]]:
    """Mezcla, ordena por longitud dentro de bloques grandes y arma lotes; luego mezcla los lotes.

    Así los lotes tienen textos de largo parecido (menos relleno) sin perder aleatoriedad.
    """
    idx = list(range(len(longitudes)))
    rng.shuffle(idx)
    bloque = batch * factor
    lotes = []
    for i in range(0, len(idx), bloque):
        trozo = sorted(idx[i : i + bloque], key=lambda j: longitudes[j])
        lotes += [trozo[k : k + batch] for k in range(0, len(trozo), batch)]
    rng.shuffle(lotes)
    return lotes


# --------------------------------------------------------------- estimador


class EstimadorTransformer:
    """Implementa la interfaz EstimadorNivel: probabilidades(textos) -> (n, 6)."""

    def __init__(self, modelo, tokenizer, max_len: int = 512, batch_eval: int = 64, device=None, nombre=None):
        import torch

        self.modelo = modelo
        self.tokenizer = tokenizer
        self.max_len = max_len
        self.batch_eval = batch_eval
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.modelo.to(self.device)
        self.nombre = nombre or f"transformer-{getattr(modelo.config, '_name_or_path', 'modelo')}"
        self.idiomas: list[str] | None = None  # idiomas con que se entrenó (lo usa clasificar_multilingue)

    def probabilidades(self, textos: Sequence[str]) -> np.ndarray:
        import torch

        textos = list(textos)
        if not textos:
            return np.zeros((0, len(NIVELES)))
        self.modelo.eval()
        orden = np.argsort([len(t) for t in textos])  # lotes de largo parecido
        salida = np.zeros((len(textos), len(NIVELES)))
        usar_amp = self.device == "cuda" or str(self.device).startswith("cuda")
        with torch.inference_mode():
            for i in range(0, len(textos), self.batch_eval):
                ids = orden[i : i + self.batch_eval]
                enc = self.tokenizer(
                    [textos[j] for j in ids], truncation=True, max_length=self.max_len, padding=True, return_tensors="pt"
                ).to(self.device)
                with torch.autocast(device_type="cuda", dtype=torch.float16, enabled=usar_amp):
                    logits = self.modelo(**enc).logits
                salida[ids] = torch.softmax(logits.float(), dim=-1).cpu().numpy()
        return salida

    def predecir(self, textos: Sequence[str]) -> np.ndarray:
        return self.probabilidades(textos).argmax(axis=1)

    def guardar(self, carpeta: pathlib.Path, extra: dict | None = None) -> None:
        carpeta = pathlib.Path(carpeta)
        carpeta.mkdir(parents=True, exist_ok=True)
        self.modelo.save_pretrained(carpeta)
        self.tokenizer.save_pretrained(carpeta)
        datos = {"max_len": self.max_len, "batch_eval": self.batch_eval, "nombre": self.nombre, **(extra or {})}
        (carpeta / ARCHIVO_CONFIG).write_text(json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def cargar(cls, carpeta: pathlib.Path, device=None) -> "EstimadorTransformer":
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        carpeta = pathlib.Path(carpeta)
        datos = json.loads((carpeta / ARCHIVO_CONFIG).read_text(encoding="utf-8"))
        modelo = AutoModelForSequenceClassification.from_pretrained(carpeta)
        tokenizer = AutoTokenizer.from_pretrained(carpeta)
        est = cls(modelo, tokenizer, datos["max_len"], datos["batch_eval"], device, datos.get("nombre"))
        est.idiomas = datos.get("idiomas")  # None en modelos viejos (solo inglés, sin declarar)
        return est


# ------------------------------------------------------------- entrenamiento


def _evaluar_qwk(estimador: EstimadorTransformer, textos, y) -> tuple[float, float, float]:
    from gapwise.servicios.nivel import metricas

    probs = estimador.probabilidades(textos)
    p = probs.argmax(axis=1)
    import torch

    perdida = float(
        torch.nn.functional.nll_loss(torch.log(torch.tensor(probs).clamp_min(1e-9)), torch.tensor(y)).item()
    )
    return metricas.qwk(y, p), metricas.exactitud(y, p), perdida


def entrenar(
    textos_train: Sequence[str],
    y_train: np.ndarray,
    textos_val: Sequence[str],
    y_val: np.ndarray,
    config: ConfigTransformer | None = None,
    log: Callable[[str], None] = print,
) -> tuple[EstimadorTransformer, Historial]:
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer, DataCollatorWithPadding
    from transformers import get_linear_schedule_with_warmup

    cfg = config or ConfigTransformer()
    fijar_semilla(cfg.semilla)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    usar_amp = cfg.fp16 and device == "cuda"

    tokenizer = AutoTokenizer.from_pretrained(cfg.modelo_base)
    modelo = AutoModelForSequenceClassification.from_pretrained(
        cfg.modelo_base,
        num_labels=len(NIVELES),
        id2label=dict(enumerate(NIVELES)),
        label2id={n: i for i, n in enumerate(NIVELES)},
        # Si el checkpoint ya trae una cabeza de clasificación de otro tamaño, se reemplaza.
        ignore_mismatched_sizes=True,
    )
    entrenables, totales = congelar(modelo, cfg.capas_congeladas, cfg.congelar_embeddings)
    modelo.to(device)
    log(f"Modelo {cfg.modelo_base}: {entrenables / 1e6:.1f} M de {totales / 1e6:.1f} M parámetros entrenables; device={device}")

    # Tokenización una sola vez, sin relleno (el relleno se hace por lote).
    enc = tokenizer(list(textos_train), truncation=True, max_length=cfg.max_len)
    ejemplos = [{"input_ids": ids, "attention_mask": m, "labels": int(l)}
                for ids, m, l in zip(enc["input_ids"], enc["attention_mask"], y_train)]
    longitudes = [len(e["input_ids"]) for e in ejemplos]
    colador = DataCollatorWithPadding(tokenizer, pad_to_multiple_of=8 if usar_amp else None)

    # Optimizador: la cabeza aprende más rápido que el encoder; sin weight decay en sesgos y LayerNorm.
    prefijo = modelo.base_model_prefix
    grupos = {"enc_decay": [], "enc_nodecay": [], "cab_decay": [], "cab_nodecay": []}
    for nombre, p in modelo.named_parameters():
        if not p.requires_grad:
            continue
        cab = not nombre.startswith(prefijo)
        sin_decay = nombre.endswith("bias") or "LayerNorm" in nombre or "layer_norm" in nombre or ".norm" in nombre
        grupos[("cab" if cab else "enc") + ("_nodecay" if sin_decay else "_decay")].append(p)
    optim = torch.optim.AdamW(
        [
            {"params": grupos["enc_decay"], "lr": cfg.lr, "weight_decay": cfg.weight_decay},
            {"params": grupos["enc_nodecay"], "lr": cfg.lr, "weight_decay": 0.0},
            {"params": grupos["cab_decay"], "lr": cfg.lr_cabeza, "weight_decay": cfg.weight_decay},
            {"params": grupos["cab_nodecay"], "lr": cfg.lr_cabeza, "weight_decay": 0.0},
        ]
    )
    pasos_por_epoca = math.ceil(len(ejemplos) / cfg.batch)
    total_pasos = pasos_por_epoca * cfg.epocas
    planificador = get_linear_schedule_with_warmup(optim, int(cfg.warmup * total_pasos), total_pasos)
    escalador = torch.amp.GradScaler("cuda", enabled=usar_amp)
    pesos = torch.tensor(pesos_por_clase(np.asarray(y_train)), dtype=torch.float32, device=device) if cfg.pesos_clase else None
    perdida_fn = torch.nn.CrossEntropyLoss(weight=pesos)

    estimador = EstimadorTransformer(modelo, tokenizer, cfg.max_len, cfg.batch_eval, device, f"{cfg.modelo_base}-gapwise")
    hist = Historial(parametros_entrenables=entrenables, parametros_totales=totales)
    rng = random.Random(cfg.semilla)
    mejor_estado, sin_mejora = None, 0
    inicio = time.time()

    for epoca in range(1, cfg.epocas + 1):
        modelo.train()
        t0, suma, n = time.time(), 0.0, 0
        for lote in lotes_por_longitud(longitudes, cfg.batch, rng):
            datos = colador([ejemplos[i] for i in lote])
            datos = {k: v.to(device) for k, v in datos.items()}
            etiquetas = datos.pop("labels")
            with torch.autocast(device_type="cuda", dtype=torch.float16, enabled=usar_amp):
                logits = modelo(**datos).logits
            perdida = perdida_fn(logits.float(), etiquetas)
            optim.zero_grad(set_to_none=True)
            escalador.scale(perdida).backward()
            escalador.unscale_(optim)
            torch.nn.utils.clip_grad_norm_((p for p in modelo.parameters() if p.requires_grad), 1.0)
            escalador.step(optim)
            escalador.update()
            planificador.step()
            suma += perdida.item() * len(lote)
            n += len(lote)

        qwk_val, acc_val, perdida_val = _evaluar_qwk(estimador, textos_val, np.asarray(y_val))
        fila = {
            "epoca": epoca,
            "perdida_train": round(suma / max(n, 1), 4),
            "perdida_validation": round(perdida_val, 4),
            "exactitud_validation": round(acc_val, 4),
            "qwk_validation": round(qwk_val, 4),
            "segundos": round(time.time() - t0, 1),
        }
        hist.epocas.append(fila)
        log(f"época {epoca}: pérdida train {fila['perdida_train']:.3f} | val pérdida {perdida_val:.3f} "
            f"exactitud {100 * acc_val:.1f}% QWK {100 * qwk_val:.1f} | {fila['segundos']} s")

        if hist.mejor_qwk_validation is None or qwk_val > hist.mejor_qwk_validation:
            hist.mejor_qwk_validation, hist.mejor_epoca, sin_mejora = qwk_val, epoca, 0
            mejor_estado = {k: v.detach().to("cpu", copy=True) for k, v in modelo.state_dict().items()}
        else:
            sin_mejora += 1
            if sin_mejora >= cfg.paciencia:
                log(f"Early stopping: {cfg.paciencia} épocas sin mejorar el QWK de validation.")
                break

    if mejor_estado is not None:
        modelo.load_state_dict(mejor_estado)
    hist.segundos = round(time.time() - inicio, 1)
    log(f"Mejor época: {hist.mejor_epoca} (QWK validation {100 * hist.mejor_qwk_validation:.1f}); {hist.segundos} s en total")
    return estimador, hist


def entrenar_o_cargar(
    df, carpeta: pathlib.Path, config: ConfigTransformer | None = None, log: Callable[[str], None] = print
) -> tuple[EstimadorTransformer, Historial | None]:
    """Si `carpeta` ya tiene un modelo entrenado lo carga; si no, entrena con train/validation y lo guarda."""
    from gapwise.servicios.nivel.datos import niveles_a_indices

    carpeta = pathlib.Path(carpeta)
    if (carpeta / ARCHIVO_CONFIG).exists():
        log(f"Cargando modelo ya entrenado de {carpeta}")
        est = EstimadorTransformer.cargar(carpeta)
        datos = json.loads((carpeta / ARCHIVO_CONFIG).read_text(encoding="utf-8"))
        hist = Historial(**datos["historial"]) if "historial" in datos else None
        return est, hist
    cfg = config or ConfigTransformer()
    tr, va = df[df["split"] == "train"], df[df["split"] == "validation"]
    est, hist = entrenar(
        tr["text"].tolist(), niveles_a_indices(tr["cefr_level_clean"]),
        va["text"].tolist(), niveles_a_indices(va["cefr_level_clean"]),
        cfg, log,
    )
    extra = {"config": asdict(cfg), "historial": asdict(hist)}
    if "lang" in df:
        est.idiomas = sorted(df["lang"].dropna().unique().tolist())
        extra["idiomas"] = est.idiomas
    est.guardar(carpeta, extra)
    return est, hist


def evaluar(estimador: EstimadorTransformer, df, splits) -> tuple[dict[str, dict], dict[str, np.ndarray]]:
    """Métricas y predicciones por partición."""
    from gapwise.servicios.nivel import metricas
    from gapwise.servicios.nivel.datos import niveles_a_indices

    res, preds = {}, {}
    for split in splits:
        parte = df[df["split"] == split]
        if parte.empty:
            continue
        p = estimador.predecir(parte["text"].tolist())
        preds[split] = p
        res[split] = metricas.calcular(niveles_a_indices(parte["cefr_level_clean"]), p)
    return res, preds
