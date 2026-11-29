# Template de agente

Ponto de partida para novos agentes. O guia completo está em [docs/04-criando-um-novo-agente.md](../../docs/04-criando-um-novo-agente.md).

```powershell
Copy-Item -Recurse agents/_template agents/meu_agente
```

Preencha nesta ordem:

1. `evals/`: fixtures e `expected.yaml` (antes do prompt!)
2. `agent.py` → `deterministic_checks`
3. `prompt.md`
4. `config.yaml`
5. Um `cli.py` (copie o do `sql_reviewer`) e o script em `pyproject.toml`

## O que este agente lê e escreve

| Lê | Escreve |
|---|---|
| TODO | TODO (ex.: nada; só imprime o relatório) |
