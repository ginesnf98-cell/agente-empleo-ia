<p align="center"><img src="docs/portada.png" width="100%" alt="agente-empleo-ia: una página de ofertas con las que encajan rodeadas en rojo y su puntuación; el botón Solicitar lo pulsas tú"></p>

# agente-empleo-ia

**Un agente con Claude que busca ofertas de IA en remoto, valora cuánto encajan con tu CV y te deja un borrador de carta para cada una. No envía nada: tú revisas y pulsas «Solicitar».**

*English summary: a human-in-the-loop job-search agent. It reads public job-board APIs (Greenhouse, Lever, Ashby, Remotive, Arbeitnow), filters remote AI roles, scores each one against your CV with Claude, and drafts a cover letter. Guardrails are enforced in code, not just in the prompt: every claimed match must quote your CV verbatim or it is dropped, and every number in a letter must appear in your CV or the posting. It never applies on your behalf.*

---

## Por qué así

- **Calidad antes que cantidad.** Enviar cientos de candidaturas genéricas no funciona, y automatizar LinkedIn va contra sus condiciones de uso. Este agente hace la parte pesada (buscar, leer, comparar, redactar) y deja el envío a una persona.
- **Nada inventado, comprobado con código.** A los modelos les gusta adornar. Aquí el modelo tiene que copiar la frase exacta del CV que respalda cada coincidencia; si la frase no está en el CV, la coincidencia se descarta y baja la puntuación. En la carta, cada número se busca en el CV y en la oferta; si no aparece, el informe te avisa.
- **Solo fuentes públicas.** APIs de empleo pensadas para leerse: los tableros de Greenhouse, Lever y Ashby de cada empresa, y los portales Remotive y Arbeitnow.

## Cómo funciona

```mermaid
flowchart LR
    F["Fuentes públicas<br/>Greenhouse · Lever · Ashby<br/>Remotive · Arbeitnow"] --> FI["Filtros sin IA<br/>tema · remoto en tu zona<br/>duplicados · ya vistas"]
    FI --> EV["Claude Haiku<br/>evalúa el encaje"]
    EV --> VE{"¿Cada coincidencia<br/>cita el CV literal?"}
    VE -- "no" --> DES["Se descarta<br/>y baja la puntuación"]
    VE -- "sí" --> UM{"Puntuación<br/>≥ umbral"}
    UM -- "sí" --> CA["Claude Sonnet<br/>redacta la carta"]
    CA --> CO["Comprobación<br/>números · frases hechas · longitud"]
    CO --> IN["Informe.md + CSV"]
    UM -- "no" --> IN
    IN --> TU["Tú revisas y envías"]
```

1. **Buscar.** Lee las fuentes de `config.toml`. Si una falla, sigue con las demás.
2. **Filtrar sin gastar.** Se queda con las ofertas de IA (palabras clave), remotas y abiertas a tu zona: «Remote - US only» no pasa. Quita duplicados entre portales y las ofertas ya evaluadas otras semanas.
3. **Evaluar.** Un modelo barato puntúa de 0 a 100 cuánto cubre tu CV lo imprescindible y da un veredicto: aplicar, estirar o descartar. Cada coincidencia va con su cita del CV.
4. **Redactar.** Solo para las que superan el umbral, un modelo mejor escribe la carta en el idioma de la oferta, con tu motivo y tus verbos.
5. **Informe.** `salida/AAAA-MM-DD/informe.md` y `ofertas.csv`, ordenados por veredicto. Por cada oferta: lo que cubres con su prueba, lo que piden y tu CV no dice, lo que el modelo intentó afirmar sin prueba y la carta con sus avisos.

## Puesta en marcha

Necesitas Python 3.11 o superior y una clave de la API de Anthropic.

```bash
git clone https://github.com/ginesnf98-cell/agente-empleo-ia.git
cd agente-empleo-ia
python -m venv .venv && source .venv/bin/activate   # en Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env                    # pon tu ANTHROPIC_API_KEY
cp config.example.toml config.toml      # tus palabras clave, zona, empresas y motivo
cp perfil/cv.example.md perfil/cv.md    # y escribe ahí tu CV

python -m agente --sin-ia               # primero, gratis: qué ofertas encuentra
python -m agente                        # completo: evalúa y redacta
python -m pytest                        # tests (sin red ni API)
```

`config.toml`, `perfil/cv.md`, `.env` y `salida/` no se suben al repositorio.

Para que se ejecute solo cada lunes: el Programador de tareas de Windows o `cron` en Linux/macOS, con `python -m agente`.

## Coste

Cada oferta nueva cuesta una llamada al modelo barato, y solo las que pasan el umbral, una más al modelo de redacción. El tope `max_ofertas_por_ejecucion` limita el gasto por ejecución, y las ofertas ya vistas no se vuelven a pagar. Si rellenas `precios_eur_por_millon` en la config, el informe estima el gasto en euros.

## Añadir empresas

La mayoría de las empresas tecnológicas publican sus ofertas en uno de estos sistemas. El identificador sale de la dirección de su web de empleo:

| Si la web de empleo es… | En `config.toml` |
|---|---|
| `job-boards.greenhouse.io/EMPRESA` | `tipo = "greenhouse"`, `id = "EMPRESA"` |
| `jobs.lever.co/EMPRESA` | `tipo = "lever"`, `id = "EMPRESA"` |
| `jobs.ashbyhq.com/EMPRESA` | `tipo = "ashby"`, `id = "EMPRESA"` |

## Estructura

| Fichero | Qué hace |
|---|---|
| `agente/fuentes.py` | Lectura de cada API y limpieza del HTML |
| `agente/filtros.py` | Tema, remoto, duplicados y ofertas ya vistas |
| `agente/ia.py` | Evaluación, verificación de citas, carta y comprobación de la carta |
| `agente/informe.py` | Informe Markdown y CSV |
| `agente/__main__.py` | La línea de comandos que lo une todo |
| `tests/` | 19 tests con datos de ejemplo y un Claude simulado |

## Límites conocidos

- Las palabras clave deciden qué llega al modelo: si son muy estrictas, se escapan ofertas.
- Comprobar que una cita está en el CV no garantiza que la conclusión sea justa. Por eso el último paso es tuyo.
- Revisa y respeta las condiciones de uso de cada fuente; una ejecución a la semana es más que suficiente.

## Autor

Ginés Navarro Falomir · [LinkedIn](https://www.linkedin.com/in/ginés-navarro-falomir-39b912292)
