# 6. Provedores de LLM

## Disponíveis

| `--provider` | Classe | SDK | Chave | Modelo padrão |
|---|---|---|---|---|
| `deepseek` | `DeepSeekProvider` | `openai` (`base_url` da DeepSeek) | `DEEPSEEK_API_KEY` | `deepseek-chat` |
| `anthropic` | `AnthropicProvider` | `anthropic` | `ANTHROPIC_API_KEY` (ou `ant auth login`) | `claude-opus-5-5` |
| `auto` (padrão) | — | — | Usa a primeira chave encontrada, nessa ordem | — |

As chaves são lidas do ambiente ou do arquivo `.env` na pasta onde o comando roda. Veja `.env.example`.

## Como adicionar um provedor

### Caso 1: API compatível com OpenAI (OpenAI, Groq, Together, Ollama, vLLM, LM Studio...)

`DeepSeekProvider` já fala esse protocolo. Crie uma subclasse mudando só os valores:

```python
class OllamaProvider(DeepSeekProvider):
    name = "ollama"
    DEFAULT_MODEL = "qwen2.5-coder:14b"
    BASE_URL = "http://localhost:11434/v1"

    def __init__(self, model=None):
        super().__init__(model=model, api_key="ollama", base_url=self.BASE_URL)
```

Depois registre-a em `PROVIDERS` e no `choices` do `--provider` em `cli.py`. Com um modelo local, **nenhum SQL sai da sua máquina**.

### Caso 2: API com formato próprio

Implemente `chat(system, messages, tools, max_tokens) -> LLMResponse` convertendo:

1. o formato neutro de mensagens para o da API (veja `_to_anthropic` como exemplo);
2. as ferramentas `{name, description, parameters}` para o schema da API;
3. a resposta para `LLMResponse(text, tool_calls, usage, stop_reason)`;
4. os erros do SDK para `LLMError`.

Escreva um teste de conversão como `test_anthropic_format_groups_tool_results_in_one_user_message`.

## Notas por provedor

- **DeepSeek**: barata, boa em SQL, aceita tool calling. Roda com `temperature=0`. Os dados são processados na China: avalie antes de enviar código da empresa.
- **Anthropic (Claude)**: usa `effort` (padrão `medium`) para equilibrar profundidade e custo, e fallback automático no servidor se uma requisição for recusada por um classificador de segurança. O provedor tem testes de conversão de formato, mas **ainda não foi testado com uma chave real** neste projeto.
