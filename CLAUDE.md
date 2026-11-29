# CLAUDE.md — Data Engineering Agents

## Visão geral

Biblioteca de agentes de IA para **Data Engineering**, executáveis **pela CLI local** e empacotáveis como **GitHub Actions**. Projeto em dupla (eu + Aron), cada um dono de um ou mais agentes.

Proposta de valor: levar os agentes até onde o trabalho de dados já acontece (terminal, PRs, CI, jobs agendados), sem criar uma plataforma nova.

## Princípio: o nível mais simples que resolve

1. Chamada simples ao LLM
2. Workflow (passos fixos em código, LLM em alguns)
3. Agente (o modelo escolhe ferramentas e ordem)

Só suba de nível quando o eval mostrar que o nível abaixo não resolve.

## Decisões tomadas

- **Monorepo**, com `core/` compartilhado e `agents/<nome>/` por agente. Nomes de pasta com `_` (pacotes Python).
- **Loop próprio** em `core/loop.py` (~60 linhas), neutro entre provedores.
- **Provedores:** DeepSeek (API compatível com OpenAI) e Anthropic, atrás de `core/llm.py`. `FakeProvider` para testes.
- **Primeiro agente:** `sql_reviewer`, SQL puro multi-dialeto via `sqlglot`. **dbt fora do escopo** por enquanto.
- **Modo local primeiro:** CLI `sql-reviewer`. O `action.yml` existe, mas ainda não foi testado num repositório real.

## Convenções

- Todo agente produz `core.output.Finding` / `Report` (mesmo formato de saída).
- O que for objetivo vira regra determinística; ao LLM vai só o que exige julgamento.
- Ferramentas de arquivo sempre via `core/tools/files.py` (sandbox, só leitura, bloqueia `.env`/`.git`).
- O conteúdo revisado é entrada **não confiável** (prompt injection): dizer isso no prompt e validar a saída.
- Limites de tokens, iterações e arquivos ficam na config de cada agente.
- Cada agente documenta o que **lê** e o que **escreve**.
- Nunca logar secrets. Chaves vêm do `.env` (ignorado pelo git).

## Avaliação

- Todo agente tem `evals/fixtures` + `evals/expected.yaml` + `run_evals.py`, com casos limpos e de prompt injection.
- **Mudou o `prompt.md`? Rode os evals antes e depois.**
- `pytest -q` roda offline. Evals com LLM custam dinheiro.

## Comandos

```powershell
.\.venv\Scripts\Activate.ps1
pytest -q
python -m agents.sql_reviewer.evals.run_evals [--no-llm] [--mode agent] [--show]
sql-reviewer review <paths> [--dialect X] [--mode agent -v] [--no-llm]
```

## Agentes candidatos (próximos)

| Agente | Gatilho | Saída |
|---|---|---|
| Schema drift / breaking changes | PR | Modelos e dashboards afetados |
| Data quality | PR | Sugestão de testes (Great Expectations, Soda) |
| DAG reviewer | PR | Airflow/Dagster: retries, idempotência, dependências, SLAs |
| Cost optimizer | cron | Queries caras + particionamento e clustering |
| Docs & lineage | merge na main | Documentação e catálogo |

## Questões em aberto

- [ ] Open source ou uso interno/portfólio?
- [ ] Divisão de agentes entre mim e o Aron
- [ ] Testar o `action.yml` num repositório de exemplo
- [ ] Testar o `AnthropicProvider` com uma chave real
