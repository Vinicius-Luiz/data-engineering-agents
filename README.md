# Data Engineering Agents

Agentes de IA para Data Engineering que rodam **na sua máquina pela linha de comando** e, quando você quiser, **como GitHub Actions**. Projeto em dupla: cada pessoa é dona de um ou mais agentes.

O primeiro agente é o **SQL Reviewer**. Ele revisa arquivos `.sql` em qualquer dialeto que o `sqlglot` entende (Snowflake, BigQuery, Postgres, T-SQL, Spark...) e aponta problemas reais:

- joins que multiplicam linhas;
- `LEFT JOIN` anulado por um filtro no `WHERE`;
- `NOT IN` com `NULL`;
- divisão inteira;
- `DELETE` sem `WHERE`;
- filtros que impedem pruning;
- prompt injection escondido em comentários.

## Começo rápido

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
Copy-Item .env.example .env     # preencha DEEPSEEK_API_KEY ou ANTHROPIC_API_KEY
```

```powershell
sql-reviewer review agents/sql_reviewer/evals/fixtures --dialect snowflake
```

Outros modos:

```powershell
sql-reviewer review minha_query.sql --mode agent -v     # agente com ferramentas, mostrando cada passo
sql-reviewer review queries/ --no-llm                   # só regras: grátis e sem chave
sql-reviewer review queries/ -f markdown -o review.md   # relatório em Markdown
```

## Como funciona

```
.sql ──► regras determinísticas (sqlglot) ──► LLM (1 chamada, ou loop com ferramentas) ──► validação ──► relatório
```

| Modo | O que é | Custo nos evals |
|---|---|---|
| `workflow` (padrão) | Passos fixos e uma chamada ao LLM por arquivo | ~20 mil tokens |
| `agent` | O modelo decide abrir outros arquivos (definições de tabela) antes de concluir | ~58 mil tokens |
| `--no-llm` | Só as 7 regras determinísticas | 0 |

Evals atuais com DeepSeek: **12/12 casos, 100% de recall e 0 falsos positivos** nos dois modos (detalhes em [docs/05-evals.md](docs/05-evals.md)).

## Estrutura

```
core/                    núcleo reutilizável por todos os agentes
├── llm.py               provedores (DeepSeek, Anthropic, Fake) atrás de uma interface
├── loop.py              loop de agente com limites de iterações e tokens
├── tools/               ferramentas + sandbox de arquivos
├── output.py            Finding/Report + terminal, markdown, json, annotations
├── structured.py        extração tolerante de JSON
└── config.py            configuração em camadas (YAML → CLI)
agents/
├── sql_reviewer/        o agente: rules.py, tools.py, prompt.md, agent.py, cli.py, action.yml, evals/
└── _template/           ponto de partida para o próximo agente
docs/                    guia didático: o que é um agente, anatomia, como criar o próximo
tests/                   testes offline (sem rede, com FakeProvider)
```

## Documentação

Comece por [docs/README.md](docs/README.md). Ela foi escrita para quem nunca construiu um agente e termina com o passo a passo para criar o próximo.

## O que o SQL Reviewer lê e escreve

| Lê | Envia ao provedor de LLM | Escreve |
|---|---|---|
| Os `.sql` informados; no modo agent, outros `.sql` **da mesma pasta** (sandbox, só leitura) | O conteúdo desses arquivos | Nada no disco, exceto `-o arquivo` quando pedido |

## Desenvolvimento

```powershell
pytest -q                                                # testes offline
python -m agents.sql_reviewer.evals.run_evals --no-llm   # evals só com regras
python -m agents.sql_reviewer.evals.run_evals            # evals com LLM (usa a chave do .env)
```

Mudou o `prompt.md`? Rode os evals antes e depois.

## SQL dentro de notebooks

`scripts/extract_sql_from_notebooks.py` extrai queries de `.ipynb`: variáveis `SQL_* = '''...'''` (inclusive f-strings), chamadas `spark.sql('''...''')` e células `%%sql`. Placeholders de `.format()` viram `__PARAM_N__` (valores) ou um comentário (fragmentos opcionais), e cada arquivo leva um cabeçalho com a origem.

```powershell
python scripts/extract_sql_from_notebooks.py <pasta_dos_notebooks> sql/<nome>
sql-reviewer review sql/<nome> --dialect spark
```
