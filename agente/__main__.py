"""Uso:
    python -m agente                       # busca, evalúa y redacta según config.toml
    python -m agente --sin-ia              # solo busca y filtra (gratis, sin API)
    python -m agente --config otra.toml --max 10
"""
from __future__ import annotations

import argparse
import os
import sys
import tomllib
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

from . import filtros, fuentes, ia, informe


def cargar_config(path: Path) -> dict:
    with open(path, "rb") as f:
        return tomllib.load(f)


def ejecutar(config: dict, raiz: Path, sin_ia: bool = False, maximo: int | None = None,
             get_json=fuentes.get_json_http, cliente=None) -> Path:
    perfil, busq, conf_ia = config["perfil"], config["busqueda"], config.get("ia", {})
    cv = (raiz / perfil["cv"]).read_text(encoding="utf-8")

    # 1. Buscar
    ofertas, errores = [], []
    for f in config.get("fuentes", []):
        try:
            nuevas = fuentes.leer_fuente(f, get_json)
            print(f"  {f['tipo']:10s} {f.get('empresa', f.get('busqueda', '')):20s} {len(nuevas):4d} ofertas")
            ofertas += nuevas
        except Exception as e:          # una fuente caída no para las demás
            errores.append(f"{f['tipo']} {f.get('id', '')}: {e}")
            print(f"  {f['tipo']:10s} ERROR: {e}")

    # 2. Filtrar sin IA (gratis)
    total = len(ofertas)
    ofertas = [o for o in ofertas if filtros.encaja_tema(o, busq["incluir"], busq.get("excluir_titulo", []))]
    if busq.get("solo_remoto", True):
        ofertas = [o for o in ofertas if filtros.encaja_remoto(o, busq["ubicaciones_validas"])]
    ofertas = filtros.deduplicar(ofertas)

    vistas = filtros.RegistroVistas(raiz / "salida" / "vistas.json")
    nuevas = [o for o in ofertas if o not in vistas]
    tope = maximo or busq.get("max_ofertas_por_ejecucion", 25)
    nuevas = nuevas[:tope]
    print(f"\n  {total} ofertas → {len(ofertas)} de IA y en remoto → {len(nuevas)} nuevas para evaluar")

    resultados = [informe.Resultado(o) for o in nuevas]
    gasto = ia.Gasto()

    # 3. Evaluar y redactar con Claude
    if not sin_ia and nuevas:
        if cliente is None:
            import anthropic
            cliente = anthropic.Anthropic()
        m_eval = conf_ia.get("modelo_evaluar", "claude-haiku-5-5")
        m_carta = conf_ia.get("modelo_redactar", "claude-sonnet-5-5")
        umbral = conf_ia.get("umbral_carta", 60)
        for r in resultados:
            try:
                r.evaluacion = ia.evaluar(r.oferta, cv, cliente, m_eval, gasto)
                if r.evaluacion.veredicto != "descartar" and r.evaluacion.puntuacion >= umbral:
                    r.carta = ia.redactar(r.oferta, r.evaluacion, cv, perfil["motivo"], cliente, m_carta, gasto)
                vistas.marcar(r.oferta)
                print(f"  {r.evaluacion.veredicto:9s} {r.evaluacion.puntuacion:3d}  {r.oferta.empresa} · {r.oferta.titulo}")
            except Exception as e:
                errores.append(f"{r.oferta.empresa} · {r.oferta.titulo}: {e}")
        vistas.guardar()

    euros = gasto.euros(conf_ia.get("precios_eur_por_millon", {}))
    resumen = (f"{date.today().isoformat()} · {total} ofertas leídas, {len(ofertas)} de IA y en remoto, "
               f"{len(nuevas)} nuevas evaluadas · {gasto.llamadas} llamadas a Claude"
               + (f" (~{euros:.2f} €)" if euros else ""))
    if errores:
        resumen += "\n\nFuentes u ofertas con error:\n" + "\n".join(f"- {e}" for e in errores)

    salida = informe.escribir(resultados, raiz / "salida" / date.today().isoformat(), resumen)
    print(f"\n  Informe: {salida}")
    return salida


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="agente", description="Busca ofertas de IA en remoto y prepara candidaturas.")
    p.add_argument("--config", default="config.toml")
    p.add_argument("--sin-ia", action="store_true", help="solo buscar y filtrar, sin llamar a Claude")
    p.add_argument("--max", type=int, default=None, help="máximo de ofertas nuevas a evaluar")
    a = p.parse_args(argv)

    raiz = Path(a.config).resolve().parent
    load_dotenv(raiz / ".env")
    if not a.sin_ia and not os.getenv("ANTHROPIC_API_KEY"):
        print("Falta ANTHROPIC_API_KEY en .env (o usa --sin-ia).", file=sys.stderr)
        return 1
    ejecutar(cargar_config(Path(a.config)), raiz, sin_ia=a.sin_ia, maximo=a.max)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
