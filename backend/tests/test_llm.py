import pytest

from gapwise.infraestructura.llm import LLMFalso, QwenLocal, es_degenerada, limpiar_salida


def test_llm_falso_en_orden():
    llm = LLMFalso(["uno", "dos"])
    assert llm.generar([{"role": "user", "content": "a"}]) == "uno"
    assert llm.generar([{"role": "user", "content": "b"}]) == "dos"
    assert len(llm.llamadas) == 2
    with pytest.raises(RuntimeError):
        llm.generar([])


def test_llm_falso_con_funcion():
    llm = LLMFalso(lambda m: m[-1]["content"].upper())
    assert llm.generar([{"role": "user", "content": "hola"}]) == "HOLA"


class _TokenizerSimulado:
    def __init__(self):
        self.kwargs = None

    def apply_chat_template(self, mensajes, **kwargs):
        self.kwargs = kwargs
        return "PROMPT"


def test_qwen_usa_enable_thinking_false():
    tok = _TokenizerSimulado()
    q = QwenLocal(tokenizer=tok, modelo=object())
    assert q.texto_prompt([{"role": "user", "content": "x"}]) == "PROMPT"
    assert tok.kwargs["enable_thinking"] is False
    assert tok.kwargs["add_generation_prompt"] is True
    assert tok.kwargs["tokenize"] is False


def test_es_degenerada():
    assert es_degenerada("")
    assert es_degenerada("   ")
    assert not es_degenerada('{"ejercicios": []}')
    assert es_degenerada("the same words again and " * 30)
    texto_normal = " ".join(f"palabra{i}" for i in range(100))
    assert not es_degenerada(texto_normal)


def test_limpiar_think():
    assert limpiar_salida("<think>\n\n</think>\n{\"a\": 1}") == '{"a": 1}'
