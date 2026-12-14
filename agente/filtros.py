"""Filtros baratos (sin IA) y memoria de ofertas ya vistas."""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

from .modelos import Oferta


def normalizar(texto: str) -> str:
    """Minúsculas, sin tildes y con los espacios colapsados."""
    t = unicodedata.normalize("NFKD", texto or "")
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", t).strip().lower()


def _contiene(texto_norm: str, palabra: str) -> bool:
    p = normalizar(palabra)
    # Palabras cortas (AI, IA, ML) solo como palabra completa: "AI" no debe casar con "maintain".
    if len(p) <= 3:
        return re.search(rf"\b{re.escape(p)}\b", texto_norm) is not None
    return p in texto_norm


def encaja_tema(oferta: Oferta, incluir: list[str], excluir_titulo: list[str]) -> bool:
    titulo = normalizar(oferta.titulo)
    if any(_contiene(titulo, x) for x in excluir_titulo):
        return False
    texto = titulo + " " + normalizar(oferta.descripcion[:4000])
    return any(_contiene(texto, x) for x in incluir)


def encaja_remoto(oferta: Oferta, ubicaciones_validas: list[str]) -> bool:
    """Remota y abierta a donde vive el candidato.

    Una oferta «remote» restringida a otro país («Remote - US only») no vale.
    """
    ubic = normalizar(oferta.ubicacion)
    if oferta.remoto is False:
        return False
    if oferta.remoto is None and not any(_contiene(ubic, x) for x in ("remote", "remoto")):
        return False
    if not ubic:
        return True
    return any(_contiene(ubic, x) for x in ubicaciones_validas)


def deduplicar(ofertas: list[Oferta]) -> list[Oferta]:
    """La misma oferta puede salir en dos portales: se queda la primera."""
    vistas, salida = set(), []
    for o in ofertas:
        firma = (normalizar(o.empresa), normalizar(o.titulo))
        if firma in vistas:
            continue
        vistas.add(firma)
        salida.append(o)
    return salida


class RegistroVistas:
    """Guarda las claves de ofertas ya evaluadas para no pagar dos veces por ellas."""

    def __init__(self, path: Path):
        self.path = Path(path)
        try:
            self._claves = set(json.loads(self.path.read_text(encoding="utf-8")))
        except (FileNotFoundError, json.JSONDecodeError):
            self._claves = set()

    def __contains__(self, oferta: Oferta) -> bool:
        return oferta.clave in self._claves

    def marcar(self, oferta: Oferta) -> None:
        self._claves.add(oferta.clave)

    def guardar(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(sorted(self._claves)), encoding="utf-8")
