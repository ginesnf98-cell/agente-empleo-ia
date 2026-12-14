"""Tipos de datos del agente."""
from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass, field


@dataclass
class Oferta:
    fuente: str               # greenhouse | lever | ashby | remotive | arbeitnow
    id_externo: str
    empresa: str
    titulo: str
    url: str
    ubicacion: str = ""
    remoto: bool | None = None   # None = la fuente no lo dice
    descripcion: str = ""       # texto plano
    publicada: str | None = None

    @property
    def clave(self) -> str:
        """Identificador estable para no evaluar dos veces la misma oferta."""
        return hashlib.sha1(f"{self.fuente}:{self.id_externo}".encode()).hexdigest()[:16]

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Coincidencia:
    requisito: str      # lo que pide la oferta
    evidencia_cv: str   # cita literal del CV que lo respalda


@dataclass
class Evaluacion:
    puntuacion: int                       # 0-100
    veredicto: str                        # aplicar | estirar | descartar
    motivo: str
    coincidencias: list[Coincidencia] = field(default_factory=list)
    huecos: list[str] = field(default_factory=list)
    idioma: str = "es"                    # idioma de la oferta: es | en | ...
    evidencias_descartadas: list[Coincidencia] = field(default_factory=list)


@dataclass
class Carta:
    texto: str
    avisos: list[str] = field(default_factory=list)
