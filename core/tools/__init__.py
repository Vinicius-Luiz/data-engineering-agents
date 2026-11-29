"""Ferramentas: funções Python que o modelo pode pedir para executar.

Uma ferramenta tem três partes:
- `name`: como o modelo a chama;
- `description`: o modelo decide QUANDO usá-la lendo isto. Escreva como para um colega;
- `parameters`: JSON Schema dos argumentos.

O modelo nunca executa nada sozinho: ele PEDE ("chame read_file com path=x"), e o
nosso código decide se executa e devolve o resultado como texto.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Callable


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]
    func: Callable[..., Any]

    def schema(self) -> dict[str, Any]:
        return {"name": self.name, "description": self.description, "parameters": self.parameters}


class ToolRegistry:
    """Conjunto de ferramentas disponíveis para um agente."""

    def __init__(self, tools: list[Tool] | None = None, max_result_chars: int = 20_000):
        self._tools: dict[str, Tool] = {}
        self.max_result_chars = max_result_chars
        for t in tools or []:
            self.register(t)

    def register(self, tool: Tool) -> None:
        if tool.name in self._tools:
            raise ValueError(f"Ferramenta duplicada: {tool.name}")
        self._tools[tool.name] = tool

    def schemas(self) -> list[dict[str, Any]]:
        return [t.schema() for t in self._tools.values()]

    def names(self) -> list[str]:
        return list(self._tools)

    def execute(self, name: str, arguments: dict[str, Any]) -> tuple[str, bool]:
        """Executa a ferramenta e devolve (resultado_em_texto, deu_erro).

        Erros viram texto para o modelo, em vez de derrubar o programa: assim ele
        pode corrigir o pedido (ex.: caminho errado) na próxima iteração.
        """
        tool = self._tools.get(name)
        if tool is None:
            return f"Erro: ferramenta '{name}' não existe. Disponíveis: {', '.join(self._tools)}", True
        if "_invalid_json" in arguments:
            return "Erro: os argumentos não eram JSON válido. Tente de novo.", True
        try:
            result = tool.func(**arguments)
        except TypeError as e:
            return f"Erro nos argumentos de '{name}': {e}", True
        except Exception as e:  # noqa: BLE001 - qualquer falha vira feedback para o modelo
            return f"Erro ao executar '{name}': {e}", True
        text = result if isinstance(result, str) else json.dumps(result, ensure_ascii=False, indent=2, default=str)
        if len(text) > self.max_result_chars:
            text = text[: self.max_result_chars] + f"\n... [cortado: {len(text)} caracteres no total]"
        return text, False
