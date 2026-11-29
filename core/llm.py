"""Abstração do provedor de LLM.

Este é o único arquivo do projeto que conhece SDKs de provedores (OpenAI/DeepSeek,
Anthropic). Todo o resto (loop, agentes) fala com a interface `LLMProvider`.

Por que isso importa?
- Trocar de provedor vira uma flag (`--provider deepseek|anthropic`).
- Testes rodam com `FakeProvider`, sem rede e sem custo.
- Cada provedor tem um formato de mensagens diferente; aqui convertemos o nosso
  formato neutro para o formato de cada um.

Formato neutro de mensagens (uma lista de dicts):
    {"role": "user", "content": "texto"}
    {"role": "assistant", "content": "texto", "tool_calls": [ToolCall, ...]}
    {"role": "tool", "tool_call_id": "abc", "name": "read_file", "content": "resultado"}
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any, Callable, Protocol


# ---------------------------------------------------------------------------
# Tipos neutros
# ---------------------------------------------------------------------------


@dataclass
class ToolCall:
    """Pedido do modelo para executar uma ferramenta."""

    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0

    def add(self, other: "Usage") -> None:
        self.input_tokens += other.input_tokens
        self.output_tokens += other.output_tokens

    @property
    def total(self) -> int:
        return self.input_tokens + self.output_tokens


@dataclass
class LLMResponse:
    """Resposta de uma chamada ao modelo, já no formato neutro."""

    text: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)
    stop_reason: str = "end"  # "end" | "tool_calls" | "max_tokens" | "refusal"


class LLMError(RuntimeError):
    """Erro ao falar com o provedor (rede, autenticação, recusa...)."""


class LLMProvider(Protocol):
    """Contrato que todo provedor implementa."""

    name: str
    model: str

    def chat(
        self,
        system: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        max_tokens: int = 8000,
    ) -> LLMResponse: ...


# `tools` usa um schema neutro, igual para todos os provedores:
#   {"name": str, "description": str, "parameters": <JSON Schema>}


# ---------------------------------------------------------------------------
# DeepSeek (API compatível com OpenAI)
# ---------------------------------------------------------------------------


class DeepSeekProvider:
    """DeepSeek via SDK `openai`, só trocando a `base_url`.

    Qualquer provedor "compatível com OpenAI" (OpenAI, Groq, Ollama, vLLM...) pode
    reaproveitar esta classe mudando `base_url`, `model` e a variável da chave.
    """

    name = "deepseek"
    DEFAULT_MODEL = "deepseek-chat"
    BASE_URL = "https://api.deepseek.com"

    def __init__(self, model: str | None = None, api_key: str | None = None, base_url: str | None = None):
        from openai import OpenAI  # import tardio: só exige o pacote se usar o provedor

        key = api_key or os.getenv("DEEPSEEK_API_KEY")
        if not key:
            raise LLMError("DEEPSEEK_API_KEY não definida (coloque no .env ou no ambiente).")
        self.model = model or self.DEFAULT_MODEL
        self._client = OpenAI(api_key=key, base_url=base_url or self.BASE_URL, timeout=120, max_retries=2)

    def chat(self, system, messages, tools=None, max_tokens=8000) -> LLMResponse:
        import openai

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}] + [self._to_openai(m) for m in messages],
            "max_tokens": max_tokens,
            "temperature": 0,  # revisão de código: queremos respostas estáveis
        }
        if tools:
            payload["tools"] = [
                {"type": "function", "function": {"name": t["name"], "description": t["description"], "parameters": t["parameters"]}}
                for t in tools
            ]
        try:
            resp = self._client.chat.completions.create(**payload)
        except openai.AuthenticationError as e:
            raise LLMError(f"Chave DeepSeek inválida: {e}") from e
        except openai.RateLimitError as e:
            raise LLMError(f"Limite de requisições/saldo na DeepSeek: {e}") from e
        except openai.APIStatusError as e:
            raise LLMError(f"DeepSeek respondeu {e.status_code}: {e}") from e
        except openai.APIConnectionError as e:
            raise LLMError(f"Falha de conexão com a DeepSeek: {e}") from e

        choice = resp.choices[0]
        msg = choice.message
        calls = []
        for tc in msg.tool_calls or []:
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {"_invalid_json": tc.function.arguments}
            calls.append(ToolCall(id=tc.id, name=tc.function.name, arguments=args))
        stop = {"tool_calls": "tool_calls", "length": "max_tokens"}.get(choice.finish_reason, "end")
        usage = Usage(resp.usage.prompt_tokens, resp.usage.completion_tokens) if resp.usage else Usage()
        return LLMResponse(text=msg.content or "", tool_calls=calls, usage=usage, stop_reason=stop)

    @staticmethod
    def _to_openai(m: dict[str, Any]) -> dict[str, Any]:
        if m["role"] == "tool":
            return {"role": "tool", "tool_call_id": m["tool_call_id"], "content": m["content"]}
        if m["role"] == "assistant" and m.get("tool_calls"):
            return {
                "role": "assistant",
                "content": m.get("content") or "",
                "tool_calls": [
                    {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": json.dumps(c.arguments)}}
                    for c in m["tool_calls"]
                ],
            }
        return {"role": m["role"], "content": m["content"]}


# ---------------------------------------------------------------------------
# Anthropic (Claude)
# ---------------------------------------------------------------------------


class AnthropicProvider:
    """Claude via SDK oficial `anthropic`.

    Diferenças de formato em relação à OpenAI (que esta classe esconde):
    - o prompt de sistema é um parâmetro separado, não uma mensagem;
    - chamadas de ferramenta vêm como blocos `tool_use` dentro de `content`;
    - resultados voltam como blocos `tool_result` numa mensagem de `user`.
    """

    name = "anthropic"
    DEFAULT_MODEL = "claude-opus-5-5"

    def __init__(self, model: str | None = None, api_key: str | None = None, effort: str = "medium"):
        import anthropic

        # Sem api_key explícita o SDK resolve sozinho (ANTHROPIC_API_KEY, `ant auth login`...).
        self.model = model or self.DEFAULT_MODEL
        self.effort = effort
        self._client = anthropic.Anthropic(api_key=api_key) if api_key else anthropic.Anthropic()

    def chat(self, system, messages, tools=None, max_tokens=8000) -> LLMResponse:
        import anthropic

        payload: dict[str, Any] = {
            "model": self.model,
            "max_tokens": max_tokens,
            "system": system,
            "messages": self._to_anthropic(messages),
            "output_config": {"effort": self.effort},
            # Se um classificador de segurança recusar, o servidor tenta outro modelo.
            "betas": ["server-side-fallback-2026-07-01"],
            "fallbacks": "default",
        }
        if tools:
            payload["tools"] = [
                {"name": t["name"], "description": t["description"], "input_schema": t["parameters"]} for t in tools
            ]
        try:
            resp = self._client.beta.messages.create(**payload)
        except anthropic.AuthenticationError as e:
            raise LLMError(f"Credencial Anthropic inválida: {e}") from e
        except anthropic.RateLimitError as e:
            raise LLMError(f"Rate limit na Anthropic: {e}") from e
        except anthropic.APIStatusError as e:
            raise LLMError(f"Anthropic respondeu {e.status_code}: {e}") from e
        except anthropic.APIConnectionError as e:
            raise LLMError(f"Falha de conexão com a Anthropic: {e}") from e

        if resp.stop_reason == "refusal":
            return LLMResponse(text="", stop_reason="refusal")
        text = "".join(b.text for b in resp.content if b.type == "text")
        calls = [ToolCall(id=b.id, name=b.name, arguments=dict(b.input)) for b in resp.content if b.type == "tool_use"]
        stop = {"tool_use": "tool_calls", "max_tokens": "max_tokens"}.get(resp.stop_reason, "end")
        return LLMResponse(
            text=text,
            tool_calls=calls,
            usage=Usage(resp.usage.input_tokens, resp.usage.output_tokens),
            stop_reason=stop,
        )

    @staticmethod
    def _to_anthropic(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for m in messages:
            if m["role"] == "tool":
                block = {"type": "tool_result", "tool_use_id": m["tool_call_id"], "content": m["content"]}
                # Resultados consecutivos vão juntos numa única mensagem de user.
                if out and out[-1]["role"] == "user" and isinstance(out[-1]["content"], list):
                    out[-1]["content"].append(block)
                else:
                    out.append({"role": "user", "content": [block]})
            elif m["role"] == "assistant" and m.get("tool_calls"):
                content: list[dict[str, Any]] = []
                if m.get("content"):
                    content.append({"type": "text", "text": m["content"]})
                content += [{"type": "tool_use", "id": c.id, "name": c.name, "input": c.arguments} for c in m["tool_calls"]]
                out.append({"role": "assistant", "content": content})
            else:
                out.append({"role": m["role"], "content": m["content"]})
        return out


# ---------------------------------------------------------------------------
# Fake (testes e modo offline)
# ---------------------------------------------------------------------------


class FakeProvider:
    """Provedor roteirizado: devolve respostas pré-definidas, em ordem.

    Pode receber `LLMResponse`s prontas ou uma função `(system, messages, tools) -> LLMResponse`.
    Guarda cada chamada em `self.calls` para os testes inspecionarem.
    """

    name = "fake"

    def __init__(self, responses: list[LLMResponse] | Callable[..., LLMResponse] | None = None, model: str = "fake-model"):
        self.model = model
        self._responses = responses if responses is not None else [LLMResponse(text='{"findings": []}')]
        self.calls: list[dict[str, Any]] = []

    def chat(self, system, messages, tools=None, max_tokens=8000) -> LLMResponse:
        self.calls.append({"system": system, "messages": [dict(m) for m in messages], "tools": tools})
        if callable(self._responses):
            return self._responses(system, messages, tools)
        if not self._responses:
            return LLMResponse(text='{"findings": []}')
        return self._responses.pop(0) if len(self._responses) > 1 else self._responses[0]


# ---------------------------------------------------------------------------
# Fábrica
# ---------------------------------------------------------------------------

PROVIDERS = {"deepseek": DeepSeekProvider, "anthropic": AnthropicProvider, "fake": FakeProvider}


def get_provider(name: str | None = None, model: str | None = None) -> LLMProvider:
    """Cria o provedor pelo nome. Com `name=None`/"auto", escolhe pela chave disponível."""
    if not name or name == "auto":
        if os.getenv("DEEPSEEK_API_KEY"):
            name = "deepseek"
        elif os.getenv("ANTHROPIC_API_KEY"):
            name = "anthropic"
        else:
            raise LLMError(
                "Nenhuma chave encontrada. Defina DEEPSEEK_API_KEY ou ANTHROPIC_API_KEY, "
                "ou use --no-llm para rodar só as regras determinísticas."
            )
    if name not in PROVIDERS:
        raise LLMError(f"Provedor desconhecido: {name}. Opções: {', '.join(PROVIDERS)}")
    cls = PROVIDERS[name]
    return cls(model=model) if model else cls()
