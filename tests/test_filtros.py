from agente import filtros
from agente.modelos import Oferta

UBIC = ["spain", "españa", "europe", "emea", "eu", "worldwide", "anywhere"]


def oferta(titulo="AI Engineer", ubic="Remote - Europe", remoto=True, desc=""):
    return Oferta("t", titulo, "Emp", titulo, "u", ubic, remoto, desc)


def test_palabras_cortas_solo_como_palabra_completa():
    assert filtros.encaja_tema(oferta("AI Engineer"), ["AI"], [])
    assert not filtros.encaja_tema(oferta("Maintenance Technician", desc="maintain plants"), ["AI"], [])


def test_excluir_por_titulo():
    assert not filtros.encaja_tema(oferta("Senior Staff ML Engineer"), ["ML"], ["Senior Staff"])


def test_tildes_no_importan():
    assert filtros.encaja_tema(oferta("Ingeniero de automatizacion"), ["automatización"], [])


def test_remoto_restringido_a_otro_pais_no_vale():
    assert not filtros.encaja_remoto(oferta(ubic="USA only"), UBIC)
    assert filtros.encaja_remoto(oferta(ubic="Remote, EU"), UBIC)
    assert filtros.encaja_remoto(oferta(ubic="United Kingdom, Spain"), UBIC)


def test_presencial_o_desconocido_no_pasa():
    assert not filtros.encaja_remoto(oferta(remoto=False, ubic="Spain"), UBIC)
    assert not filtros.encaja_remoto(oferta(remoto=None, ubic="Madrid"), UBIC)


def test_deduplicar_misma_oferta_en_dos_portales():
    a, b = oferta("Applied AI Engineer"), oferta("Applied AI Engineer")
    b.fuente = "otra"
    assert len(filtros.deduplicar([a, b])) == 1


def test_registro_vistas(tmp_path):
    r = filtros.RegistroVistas(tmp_path / "v.json")
    o = oferta()
    assert o not in r
    r.marcar(o)
    r.guardar()
    assert o in filtros.RegistroVistas(tmp_path / "v.json")
