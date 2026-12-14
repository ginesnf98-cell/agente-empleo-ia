import json
import tomllib
from pathlib import Path

from agente.__main__ import ejecutar
from conftest import ROOT, ClienteFalso, get_json_falso


def test_flujo_completo_sin_red(tmp_path):
    (tmp_path / "perfil").mkdir()
    (tmp_path / "perfil" / "cv.md").write_text((ROOT / "perfil" / "cv.example.md").read_text(encoding="utf-8"),
                                               encoding="utf-8")
    config = tomllib.loads((ROOT / "config.example.toml").read_text(encoding="utf-8"))
    config["fuentes"] = [{"tipo": t, "id": "x", "empresa": t} for t in ("greenhouse", "lever", "ashby")] + \
                        [{"tipo": "remotive"}, {"tipo": "arbeitnow"}]

    evaluacion = json.dumps({"puntuacion": 75, "veredicto": "aplicar", "motivo": "encaja", "idioma": "en",
                             "coincidencias": [{"requisito": "LLM",
                                                "evidencia_cv": "Desarrollé un asistente con Claude que responde dudas"}],
                             "huecos": []})
    carta = "Dear Hiring Team,\n\n" + "I built an assistant with Claude. " * 30 + "\n\nLaura Ejemplo Gómez"
    cliente = ClienteFalso([evaluacion, carta] * 10)

    informe = ejecutar(config, tmp_path, get_json=get_json_falso, cliente=cliente)
    texto = informe.read_text(encoding="utf-8")
    # remoto y de IA: greenhouse#1, lever#abc, ashby#u2, remotive#11 (arbeitnow#agents duplicada)
    assert texto.count("## ") == 4
    assert "Revenue Accountant" not in texto and "USA only" not in texto
    assert "Nada se ha enviado" in texto
    assert (informe.parent / "ofertas.csv").exists()
    # la segunda ejecución no vuelve a evaluar lo ya visto
    cliente2 = ClienteFalso([])
    ejecutar(config, tmp_path, get_json=get_json_falso, cliente=cliente2)
    assert cliente2.prompts == []
