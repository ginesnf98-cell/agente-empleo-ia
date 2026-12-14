"""Informe para la persona: qué ofertas merecen la pena, por qué y con qué carta."""
from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from .modelos import Carta, Evaluacion, Oferta

ORDEN = {"aplicar": 0, "estirar": 1, "descartar": 2}


@dataclass
class Resultado:
    oferta: Oferta
    evaluacion: Evaluacion | None = None
    carta: Carta | None = None


def _ordenar(resultados: list[Resultado]) -> list[Resultado]:
    def clave(r: Resultado):
        ev = r.evaluacion
        return (ORDEN.get(ev.veredicto, 3) if ev else 4, -(ev.puntuacion if ev else 0))
    return sorted(resultados, key=clave)


def escribir(resultados: list[Resultado], carpeta: Path, resumen: str) -> Path:
    carpeta.mkdir(parents=True, exist_ok=True)
    res = _ordenar(resultados)

    lineas = ["# Ofertas de esta semana", "", resumen, "",
              "Nada se ha enviado: revisa cada carta, corrige lo que haga falta y envíala tú.", "",
              "| Veredicto | Puntos | Empresa | Puesto | Ubicación |", "|---|---|---|---|---|"]
    for r in res:
        o, ev = r.oferta, r.evaluacion
        lineas.append(f"| {ev.veredicto if ev else 'sin evaluar'} | {ev.puntuacion if ev else '–'} | "
                      f"{o.empresa} | [{o.titulo}]({o.url}) | {o.ubicacion or '–'} |")

    for r in res:
        o, ev = r.oferta, r.evaluacion
        if not ev or ev.veredicto == "descartar":
            continue
        lineas += ["", "---", "", f"## {o.empresa} · {o.titulo}", "",
                   f"[Ver oferta]({o.url}) · {o.ubicacion or 'ubicación no indicada'} · "
                   f"{ev.veredicto}, {ev.puntuacion}/100", "", ev.motivo, "",
                   "**Lo que cubres (con la frase del CV que lo prueba)**", ""]
        lineas += [f"- {c.requisito}: «{c.evidencia_cv}»" for c in ev.coincidencias]
        if ev.huecos:
            lineas += ["", "**Lo que piden y tu CV no dice**", ""] + [f"- {h}" for h in ev.huecos]
        if ev.evidencias_descartadas:
            lineas += ["", "**Descartado por no estar en tu CV** (el modelo lo afirmó sin cita literal)", ""]
            lineas += [f"- {c.requisito}" for c in ev.evidencias_descartadas]
        if r.carta:
            lineas += ["", "**Borrador de carta**", ""] + ["> " + l if l else ">" for l in r.carta.texto.splitlines()]
            if r.carta.avisos:
                lineas += ["", "**Revisa antes de enviar**", ""] + [f"- {a}" for a in r.carta.avisos]

    md = carpeta / "informe.md"
    md.write_text("\n".join(lineas) + "\n", encoding="utf-8")

    with open(carpeta / "ofertas.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["veredicto", "puntuacion", "empresa", "puesto", "ubicacion", "url", "fuente", "motivo"])
        for r in res:
            o, ev = r.oferta, r.evaluacion
            w.writerow([ev.veredicto if ev else "", ev.puntuacion if ev else "", o.empresa, o.titulo,
                        o.ubicacion, o.url, o.fuente, ev.motivo if ev else ""])
    return md
