"""Extrair JSON da resposta do modelo, com tolerância.

Mesmo pedindo "responda só com JSON", modelos às vezes envolvem a resposta em
```json ... ``` ou escrevem uma frase antes. Aqui achamos o primeiro objeto JSON
válido no texto. Se nada for válido, levantamos erro em vez de inventar.
"""

from __future__ import annotations

import json
import re
from typing import Any

_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)


class StructuredOutputError(ValueError):
    pass


def extract_json(text: str) -> Any:
    text = (text or "").strip()
    candidates = [m.group(1).strip() for m in _FENCE.finditer(text)] + [text]
    for candidate in candidates:
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass
    # Último recurso: o primeiro trecho balanceado que começa com '{'.
    decoder = json.JSONDecoder()
    for i, ch in enumerate(text):
        if ch == "{":
            try:
                obj, _ = decoder.raw_decode(text[i:])
                return obj
            except json.JSONDecodeError:
                continue
    raise StructuredOutputError(f"Resposta sem JSON válido: {text[:200]!r}")
