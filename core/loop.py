"""O loop de agente: o coração de qualquer agente com ferramentas.

    ┌─────────────────────────────────────────────────────────┐
    │ 1. manda (sistema + histórico + ferramentas) ao modelo  │
    │ 2. o modelo responde com texto e/ou pedidos de tool     │
    │ 3. sem pedidos de tool?  → terminou, devolve o texto    │
    │ 4. executa cada tool, anexa os resultados ao histórico  │
    │ 5. volta ao passo 1 (até o limite de iterações/tokens)  │
    └─────────────────────────────────────────────────────────┘

São ~60 linhas. Frameworks de agentes fazem essencialmente isto, com mais
conveniências. Escrever o loop à mão é a melhor forma de entender o que acontece.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from core.llm import LLMProvider, LLMResponse, Usage
from core.tools import ToolRegistry


@dataclass
class Step:
    """Um evento do loop, para depuração e para o modo `--verbose`."""

    kind: str  # "model" | "tool" | "limit"
    detail: str
    data: dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentResult:
    text: str
    steps: list[Step]
    usage: Usage
    iterations: int
    stopped_by_limit: bool = False


def run_agent(
    provider: LLMProvider,
    system: str,
    task: str,
    tools: ToolRegistry,
    max_iterations: int = 8,
    max_total_tokens: int = 200_000,
    max_tokens_per_call: int = 8000,
    on_step: Callable[[Step], None] | None = None,
) -> AgentResult:
    """Roda o loop até o modelo parar de pedir ferramentas ou estourar um limite.

    Limites existem por custo e segurança: um agente sem teto pode entrar em ciclo
    (ler o mesmo arquivo para sempre) e gastar dinheiro sem entregar nada.
    """
    messages: list[dict[str, Any]] = [{"role": "user", "content": task}]
    steps: list[Step] = []
    usage = Usage()

    def emit(step: Step) -> None:
        steps.append(step)
        if on_step:
            on_step(step)

    for iteration in range(1, max_iterations + 1):
        response: LLMResponse = provider.chat(system, messages, tools=tools.schemas(), max_tokens=max_tokens_per_call)
        usage.add(response.usage)
        emit(
            Step(
                "model",
                f"iteração {iteration}: {len(response.tool_calls)} chamada(s) de ferramenta",
                {"text": response.text, "tool_calls": [c.name for c in response.tool_calls], "tokens": response.usage.total},
            )
        )

        if not response.tool_calls:
            return AgentResult(response.text, steps, usage, iteration)

        messages.append({"role": "assistant", "content": response.text, "tool_calls": response.tool_calls})
        for call in response.tool_calls:
            result, is_error = tools.execute(call.name, call.arguments)
            emit(Step("tool", f"{call.name}({_short(call.arguments)})", {"error": is_error, "result": result[:300]}))
            messages.append({"role": "tool", "tool_call_id": call.id, "name": call.name, "content": result})

        if usage.total >= max_total_tokens:
            emit(Step("limit", f"orçamento de tokens atingido ({usage.total})"))
            break
    else:
        emit(Step("limit", f"limite de {max_iterations} iterações atingido"))

    # Estourou um limite: pede a resposta final SEM ferramentas, para não perder o trabalho feito.
    messages.append({"role": "user", "content": "Limite atingido. Responda agora com o resultado final, sem chamar ferramentas."})
    final = provider.chat(system, messages, tools=None, max_tokens=max_tokens_per_call)
    usage.add(final.usage)
    emit(Step("model", "resposta final forçada", {"text": final.text, "tokens": final.usage.total}))
    return AgentResult(final.text, steps, usage, len([s for s in steps if s.kind == "model"]), stopped_by_limit=True)


def _short(args: dict[str, Any], limit: int = 80) -> str:
    text = ", ".join(f"{k}={v!r}" for k, v in args.items())
    return text if len(text) <= limit else text[: limit - 3] + "..."
