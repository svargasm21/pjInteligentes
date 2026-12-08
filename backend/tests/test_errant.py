"""Confirma que ERRANT y spaCy funcionan juntos en este entorno."""

from gapwise.infraestructura.nlp import anotador_errant


def test_errant_ejemplo_oficial():
    a = anotador_errant()
    orig = a.parse("This are gramamtical sentence .")
    corr = a.parse("This is a grammatical sentence .")
    tipos = [e.type for e in a.annotate(orig, corr)]
    assert tipos == ["R:VERB:SVA", "M:DET", "R:SPELL"]
