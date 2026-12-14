"""Las dos llamadas a Claude: evaluar el encaje y redactar la carta.

La regla del proyecto es que nada se inventa, y se comprueba con código, no solo
con el prompt:
  - cada coincidencia entre la oferta y el CV debe traer una cita LITERAL del CV;
    si la cita no está en el CV, la coincidencia se descarta;
  - cada número de la carta debe aparecer en el CV o en la oferta.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from .filtros import normalizar
from .modelos import Carta, Coincidencia, Evaluacion, Oferta

MAX_DESCRIPCION = 8000   # caracteres de la oferta que se mandan al modelo


@dataclass
class Gasto:
    """Tokens consumidos en esta ejecución (los precios se ponen en la config)."""
    entrada: int = 0
    salida: int = 0
    llamadas: int = 0
    por_modelo: dict = field(default_factory=dict)

    def sumar(self, modelo: str, usage) -> None:
        e, s = getattr(usage, "input_tokens", 0), getattr(usage, "output_tokens", 0)
        self.entrada += e
        self.salida += s
        self.llamadas += 1
        m = self.por_modelo.setdefault(modelo, [0, 0])
        m[0] += e
        m[1] += s

    def euros(self, precios: dict) -> float:
        """precios = {modelo: [€ por millón de tokens de entrada, € por millón de salida]}"""
        total = 0.0
        for modelo, (e, s) in self.por_modelo.items():
            pe, ps = precios.get(modelo, [0, 0])
            total += e / 1e6 * pe + s / 1e6 * ps
        return total


def _texto(respuesta) -> str:
    return "".join(b.text for b in respuesta.content if getattr(b, "type", "text") == "text")


def _extraer_json(texto: str) -> dict:
    m = re.search(r"\{.*\}", texto, flags=re.S)
    if not m:
        raise ValueError("La respuesta no trae JSON")
    return json.loads(m.group(0))


# ── Evaluar ──────────────────────────────────────────────────────────────────

PROMPT_EVALUAR = """Eres un seleccionador técnico. Compara la oferta con el CV y devuelve SOLO un JSON.

Reglas:
- Cada coincidencia lleva "evidencia_cv": una frase COPIADA LITERALMENTE del CV (mínimo 4 palabras, sin cambiar ni una).
  Si no puedes copiar una frase literal que lo respalde, no es una coincidencia: va a "huecos".
- No cuentes como experiencia lo que el CV no dice. Un curso no es experiencia; una herramienta en la lista
  de habilidades no es haberla usado en producción.
- "puntuacion": 0-100, cuánto cubre el CV los requisitos imprescindibles de la oferta.
- "veredicto": "aplicar" (cubre lo imprescindible), "estirar" (cubre parte, merece la pena intentarlo)
  o "descartar".
- "idioma": idioma en que está escrita la oferta, en código ISO ("es", "en", ...).

Formato:
{{"puntuacion": 0, "veredicto": "aplicar|estirar|descartar", "motivo": "una frase",
  "idioma": "es", "coincidencias": [{{"requisito": "...", "evidencia_cv": "..."}}],
  "huecos": ["requisito que el CV no cubre", "..."]}}

<cv>
{cv}
</cv>

<oferta empresa="{empresa}" titulo="{titulo}" ubicacion="{ubicacion}">
{descripcion}
</oferta>"""


def verificar_evidencias(coincidencias: list[Coincidencia], cv: str
                         ) -> tuple[list[Coincidencia], list[Coincidencia]]:
    """Separa las coincidencias cuya cita está de verdad en el CV de las inventadas."""
    cv_norm = normalizar(cv)
    buenas, malas = [], []
    for c in coincidencias:
        cita = normalizar(c.evidencia_cv).strip(" .\"'«»")
        if len(cita.split()) >= 4 and cita in cv_norm:
            buenas.append(c)
        else:
            malas.append(c)
    return buenas, malas


def evaluar(oferta: Oferta, cv: str, cliente, modelo: str, gasto: Gasto) -> Evaluacion:
    prompt = PROMPT_EVALUAR.format(
        cv=cv, empresa=oferta.empresa, titulo=oferta.titulo,
        ubicacion=oferta.ubicacion, descripcion=oferta.descripcion[:MAX_DESCRIPCION],
    )
    r = cliente.messages.create(model=modelo, max_tokens=1200,
                                messages=[{"role": "user", "content": prompt}])
    gasto.sumar(modelo, r.usage)
    d = _extraer_json(_texto(r))

    coincidencias = [Coincidencia(c.get("requisito", ""), c.get("evidencia_cv", ""))
                     for c in d.get("coincidencias", [])]
    buenas, malas = verificar_evidencias(coincidencias, cv)

    veredicto = d.get("veredicto", "descartar")
    if veredicto not in ("aplicar", "estirar", "descartar"):
        veredicto = "descartar"
    puntuacion = int(max(0, min(100, d.get("puntuacion", 0))))
    if not buenas:                       # sin ninguna prueba real no hay encaje que defender
        veredicto, puntuacion = "descartar", min(puntuacion, 20)
    elif malas:                          # castigo proporcional a lo que se inventó
        puntuacion = round(puntuacion * len(buenas) / len(coincidencias))
        if veredicto == "aplicar" and puntuacion < 60:
            veredicto = "estirar"

    return Evaluacion(
        puntuacion=puntuacion, veredicto=veredicto, motivo=d.get("motivo", ""),
        coincidencias=buenas, huecos=list(d.get("huecos", [])),
        idioma=d.get("idioma", "es"), evidencias_descartadas=malas,
    )


# ── Redactar ─────────────────────────────────────────────────────────────────

PROMPT_CARTA = """Escribe una carta de presentación para esta oferta. Idioma: el de la oferta ({idioma}).

Reglas (no negociables):
- Solo puedes afirmar lo que está en el CV o en las coincidencias de abajo. Nada inventado: ni habilidades,
  ni cifras, ni cargos, ni fechas, ni motivaciones que el candidato no haya escrito.
- Usa los verbos del propio CV. No exageres: "ayudé" no es "lideré".
- Estructura: el puesto por su nombre y el motivo del candidato; dos o tres coincidencias (lo que pide la
  oferta → qué hizo el candidato); si hay un hueco importante, una línea honesta con lo más cercano que
  tiene; cierre sencillo ofreciendo hablar.
- Entre 180 y 280 palabras. Frases cortas, primera persona.
- Prohibido: "me apasiona", "soy un apasionado", "team player", "proactivo", "dinámico",
  "I am writing to express my interest", "I am passionate", "fast learner".
- Dirígela a "Equipo de selección" / "Dear Hiring Team" salvo que la oferta nombre a una persona.
- No digas fecha de incorporación, preaviso, permiso de trabajo ni disposición a mudarse.
- Firma con el nombre que aparece en el CV.

Motivo del candidato (sus palabras): {motivo}

Coincidencias verificadas:
{coincidencias}

<cv>
{cv}
</cv>

<oferta empresa="{empresa}" titulo="{titulo}">
{descripcion}
</oferta>

Devuelve solo el texto de la carta."""

FRASES_PROHIBIDAS = ["apasion", "team player", "proactiv", "dinamic", "fast learner",
                     "writing to express my interest", "i am passionate"]


def comprobar_carta(texto: str, cv: str, oferta: Oferta) -> list[str]:
    """Avisos sobre la carta. Una carta con avisos se revisa antes de enviarla."""
    avisos = []
    fuentes = normalizar(cv + " " + oferta.descripcion + " " + oferta.titulo)
    for num in sorted(set(re.findall(r"\d+(?:[.,]\d+)*", texto))):
        variantes = {num, num.replace(".", ""), num.replace(",", "."), num.replace(".", ",")}
        if not any(v in fuentes for v in variantes):
            avisos.append(f"El número {num} no aparece ni en el CV ni en la oferta: compruébalo.")
    palabras = len(texto.split())
    if not 150 <= palabras <= 320:
        avisos.append(f"La carta tiene {palabras} palabras (objetivo: 180-280).")
    t = normalizar(texto)
    for f in FRASES_PROHIBIDAS:
        if f in t:
            avisos.append(f"Contiene una frase hecha que conviene quitar: «{f}…».")
    return avisos


def redactar(oferta: Oferta, ev: Evaluacion, cv: str, motivo: str, cliente, modelo: str,
             gasto: Gasto) -> Carta:
    lista = "\n".join(f"- {c.requisito} → «{c.evidencia_cv}»" for c in ev.coincidencias) or "- (ninguna)"
    prompt = PROMPT_CARTA.format(
        idioma=ev.idioma, motivo=motivo, coincidencias=lista, cv=cv,
        empresa=oferta.empresa, titulo=oferta.titulo,
        descripcion=oferta.descripcion[:MAX_DESCRIPCION],
    )
    r = cliente.messages.create(model=modelo, max_tokens=900,
                                messages=[{"role": "user", "content": prompt}])
    gasto.sumar(modelo, r.usage)
    texto = _texto(r).strip()
    return Carta(texto=texto, avisos=comprobar_carta(texto, cv, oferta))
