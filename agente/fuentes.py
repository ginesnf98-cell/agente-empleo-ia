"""Fuentes de ofertas: solo APIs públicas pensadas para esto.

No se hace scraping de LinkedIn ni de ninguna web que lo prohíba. Cada función
recibe `get_json` para poder probarla sin red.
"""
from __future__ import annotations

import html
import re
from collections.abc import Callable
from datetime import datetime, timezone

import requests

from .modelos import Oferta

GetJson = Callable[[str], object]

USER_AGENT = "agente-empleo-ia/1.0 (+https://github.com/ginesnf98-cell/agente-empleo-ia)"


def get_json_http(url: str, timeout: float = 20.0) -> object:
    """GET con un reintento. Devuelve el JSON ya decodificado."""
    ultimo_error: Exception | None = None
    for _ in range(2):
        try:
            r = requests.get(url, timeout=timeout, headers={"User-Agent": USER_AGENT})
            r.raise_for_status()
            return r.json()
        except (requests.RequestException, ValueError) as e:
            ultimo_error = e
    raise RuntimeError(f"No se pudo leer {url}: {ultimo_error}")


def limpiar_html(texto: str | None) -> str:
    """HTML (a veces escapado dos veces, como en Greenhouse) → texto plano legible."""
    if not texto:
        return ""
    t = html.unescape(html.unescape(texto))
    t = re.sub(r"<\s*(br|/p|/li|/h\d|/div)\s*/?>", "\n", t, flags=re.I)
    t = re.sub(r"<\s*li[^>]*>", "- ", t, flags=re.I)
    t = re.sub(r"<[^>]+>", "", t)
    t = re.sub(r"[ \t\xa0]+", " ", t)
    t = re.sub(r"\n\s*\n+", "\n\n", t)
    return t.strip()


# ── ATS de empresas concretas ────────────────────────────────────────────────

def greenhouse(id_tablero: str, empresa: str, get_json: GetJson = get_json_http) -> list[Oferta]:
    url = f"https://boards-api.greenhouse.io/v1/boards/{id_tablero}/jobs?content=true"
    datos = get_json(url)
    ofertas = []
    for j in datos.get("jobs", []):
        ubic = (j.get("location") or {}).get("name", "")
        ofertas.append(Oferta(
            fuente="greenhouse", id_externo=str(j["id"]), empresa=empresa,
            titulo=j.get("title", ""), url=j.get("absolute_url", ""),
            ubicacion=ubic, remoto=_parece_remoto(ubic),
            descripcion=limpiar_html(j.get("content")),
            publicada=j.get("updated_at"),
        ))
    return ofertas


def lever(sitio: str, empresa: str, get_json: GetJson = get_json_http) -> list[Oferta]:
    url = f"https://api.lever.co/v0/postings/{sitio}?mode=json"
    ofertas = []
    for j in get_json(url) or []:
        cat = j.get("categories") or {}
        ubic = cat.get("location", "")
        tipo = (j.get("workplaceType") or "").lower()
        remoto = True if tipo == "remote" else False if tipo in ("on-site", "hybrid") else _parece_remoto(ubic)
        partes = [j.get("descriptionPlain", "")]
        for lista in j.get("lists") or []:
            partes.append(lista.get("text", "") + "\n" + limpiar_html(lista.get("content")))
        partes.append(j.get("additionalPlain", ""))
        creada = j.get("createdAt")
        ofertas.append(Oferta(
            fuente="lever", id_externo=str(j["id"]), empresa=empresa,
            titulo=j.get("text", ""), url=j.get("hostedUrl", ""),
            ubicacion=ubic, remoto=remoto,
            descripcion="\n\n".join(p for p in partes if p).strip(),
            publicada=_desde_ms(creada),
        ))
    return ofertas


def ashby(organizacion: str, empresa: str, get_json: GetJson = get_json_http) -> list[Oferta]:
    url = f"https://api.ashbyhq.com/posting-api/job-board/{organizacion}"
    ofertas = []
    for j in get_json(url).get("jobs", []):
        if j.get("isListed") is False:
            continue
        secundarias = [s.get("location", "") for s in j.get("secondaryLocations") or []]
        ubic = ", ".join([j.get("location", "")] + secundarias).strip(", ")
        ofertas.append(Oferta(
            fuente="ashby", id_externo=str(j["id"]), empresa=empresa,
            titulo=j.get("title", ""), url=j.get("jobUrl", ""),
            ubicacion=ubic, remoto=bool(j.get("isRemote")),
            descripcion=j.get("descriptionPlain") or limpiar_html(j.get("descriptionHtml")),
            publicada=j.get("publishedAt"),
        ))
    return ofertas


# ── Portales de empleo remoto con API pública ────────────────────────────────

def remotive(busqueda: str = "AI", get_json: GetJson = get_json_http) -> list[Oferta]:
    """Portal de empleo remoto. Consultar con moderación (una vez por ejecución)."""
    url = f"https://remotive.com/api/remote-jobs?search={requests.utils.quote(busqueda)}"
    ofertas = []
    for j in get_json(url).get("jobs", []):
        ofertas.append(Oferta(
            fuente="remotive", id_externo=str(j["id"]), empresa=j.get("company_name", ""),
            titulo=j.get("title", ""), url=j.get("url", ""),
            ubicacion=j.get("candidate_required_location", ""), remoto=True,
            descripcion=limpiar_html(j.get("description")),
            publicada=j.get("publication_date"),
        ))
    return ofertas


def arbeitnow(get_json: GetJson = get_json_http) -> list[Oferta]:
    url = "https://www.arbeitnow.com/api/job-board-api"
    ofertas = []
    for j in get_json(url).get("data", []):
        ofertas.append(Oferta(
            fuente="arbeitnow", id_externo=str(j["slug"]), empresa=j.get("company_name", ""),
            titulo=j.get("title", ""), url=j.get("url", ""),
            ubicacion=j.get("location", ""), remoto=bool(j.get("remote")),
            descripcion=limpiar_html(j.get("description")),
            publicada=_desde_s(j.get("created_at")),
        ))
    return ofertas


# ── Despachador ──────────────────────────────────────────────────────────────

def leer_fuente(conf: dict, get_json: GetJson = get_json_http) -> list[Oferta]:
    tipo = conf["tipo"]
    if tipo == "greenhouse":
        return greenhouse(conf["id"], conf.get("empresa", conf["id"]), get_json)
    if tipo == "lever":
        return lever(conf["id"], conf.get("empresa", conf["id"]), get_json)
    if tipo == "ashby":
        return ashby(conf["id"], conf.get("empresa", conf["id"]), get_json)
    if tipo == "remotive":
        return remotive(conf.get("busqueda", "AI"), get_json)
    if tipo == "arbeitnow":
        return arbeitnow(get_json)
    raise ValueError(f"Fuente desconocida: {tipo}")


def _parece_remoto(texto: str) -> bool | None:
    t = (texto or "").lower()
    if any(p in t for p in ("remote", "remoto", "anywhere", "teletrabajo")):
        return True
    return None


def _desde_ms(ms) -> str | None:
    if not ms:
        return None
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).isoformat()


def _desde_s(s) -> str | None:
    if not s:
        return None
    return datetime.fromtimestamp(s, tz=timezone.utc).isoformat()
