from agente import fuentes
from conftest import get_json_falso


def test_greenhouse_desescapa_html_y_detecta_remoto():
    o = fuentes.greenhouse("x", "X", get_json_falso)
    assert len(o) == 2
    assert o[0].remoto is True and "LLM" in o[0].descripcion and "<" not in o[0].descripcion
    assert "- Python" in o[0].descripcion
    assert o[1].remoto is None


def test_lever_usa_workplace_type_y_listas():
    o = fuentes.lever("x", "X", get_json_falso)
    assert o[0].remoto is True and "Requirements" in o[0].descripcion and "- APIs" in o[0].descripcion
    assert o[1].remoto is False
    assert o[0].publicada.startswith("2025")


def test_ashby_omite_no_listadas_y_junta_ubicaciones():
    o = fuentes.ashby("x", "X", get_json_falso)
    assert [x.id_externo for x in o] == ["u1", "u2"]
    assert "Madrid" in o[0].ubicacion and o[1].descripcion.startswith("Deploy")


def test_portales():
    assert all(x.remoto for x in fuentes.remotive("AI", get_json_falso))
    a = fuentes.arbeitnow(get_json_falso)
    assert a[0].remoto is False and a[1].remoto is True


def test_despachador_y_fuente_desconocida():
    assert len(fuentes.leer_fuente({"tipo": "ashby", "id": "x"}, get_json_falso)) == 2
    try:
        fuentes.leer_fuente({"tipo": "linkedin"}, get_json_falso)
        raise AssertionError("debía fallar")
    except ValueError:
        pass
