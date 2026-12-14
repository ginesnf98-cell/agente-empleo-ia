import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
FIXTURES = Path(__file__).parent / "fixtures"


def get_json_falso(url: str):
    for nombre in ("greenhouse", "lever", "ashby", "remotive", "arbeitnow"):
        if nombre in url:
            return json.loads((FIXTURES / f"{nombre}.json").read_text(encoding="utf-8"))
    raise AssertionError(f"URL inesperada en el test: {url}")


class ClienteFalso:
    """Imita anthropic.Anthropic: devuelve respuestas fijas en orden."""

    def __init__(self, respuestas):
        self.respuestas = list(respuestas)
        self.prompts = []
        self.messages = self

    def create(self, model, max_tokens, messages):
        self.prompts.append(messages[0]["content"])
        texto = self.respuestas.pop(0)
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=texto)],
                               usage=SimpleNamespace(input_tokens=1000, output_tokens=200))


@pytest.fixture
def cv():
    return (ROOT / "perfil" / "cv.example.md").read_text(encoding="utf-8")
