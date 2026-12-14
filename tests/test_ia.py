import json

from agente import ia
from agente.modelos import Coincidencia, Oferta
from conftest import ClienteFalso

OFERTA = Oferta("t", "1", "Acme", "AI Solutions Engineer", "u", "Remote, EU", True,
                "We need Python, PLC experience and LLM assistants. 3 years.")


def _respuesta(coincidencias, puntuacion=80, veredicto="aplicar"):
    return json.dumps({"puntuacion": puntuacion, "veredicto": veredicto, "motivo": "m", "idioma": "en",
                       "coincidencias": coincidencias, "huecos": ["3 years"]})


def test_las_citas_inventadas_se_descartan(cv):
    buenas = [{"requisito": "LLM assistants",
               "evidencia_cv": "Desarrollé un asistente con Claude que responde dudas"}]
    inventada = [{"requisito": "Kubernetes", "evidencia_cv": "Desplegué clústeres de Kubernetes en producción"}]
    cliente = ClienteFalso([_respuesta(buenas + inventada)])
    ev = ia.evaluar(OFERTA, cv, cliente, "m", ia.Gasto())
    assert [c.requisito for c in ev.coincidencias] == ["LLM assistants"]
    assert [c.requisito for c in ev.evidencias_descartadas] == ["Kubernetes"]
    assert ev.puntuacion == 40 and ev.veredicto == "estirar"


def test_sin_ninguna_prueba_real_se_descarta(cv):
    cliente = ClienteFalso([_respuesta([{"requisito": "x", "evidencia_cv": "frase que no existe en el cv"}])])
    ev = ia.evaluar(OFERTA, cv, cliente, "m", ia.Gasto())
    assert ev.veredicto == "descartar" and ev.puntuacion <= 20


def test_citas_demasiado_cortas_no_valen(cv):
    v = ia.verificar_evidencias([Coincidencia("x", "Python")], cv)
    assert v[0] == []


def test_comprobar_carta_detecta_numeros_sin_respaldo(cv):
    carta = "Reduje las paradas un 12 % y gestioné un presupuesto de 50.000 €. " + "palabra " * 180
    avisos = ia.comprobar_carta(carta, cv, OFERTA)
    assert any("50.000" in a for a in avisos)
    assert not any("12" in a and "número" in a for a in avisos)


def test_comprobar_carta_frases_hechas_y_longitud(cv):
    avisos = ia.comprobar_carta("Me apasiona la IA.", cv, OFERTA)
    assert any("frase hecha" in a for a in avisos)
    assert any("palabras" in a for a in avisos)


def test_gasto():
    g = ia.Gasto()
    from types import SimpleNamespace
    g.sumar("m", SimpleNamespace(input_tokens=1_000_000, output_tokens=100_000))
    assert g.euros({"m": [1.0, 5.0]}) == 1.5
