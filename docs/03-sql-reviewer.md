# 3. SQL reviewer: guia de uso e funcionamento

## O que ele faz

Revisa arquivos `.sql` em duas camadas e entrega achados com arquivo, linha, severidade, explicação e sugestão.

```
.sql ──► [regras sqlglot] ──► [LLM: 1 chamada ou loop com ferramentas] ──► validar + dedupe ──► relatório
```

## Compatibilidade de dialetos

| Camada | Cobertura |
|---|---|
| Regras determinísticas | Os ~30 dialetos do `sqlglot` (`sql-reviewer dialects` lista todos): Snowflake, BigQuery, Postgres, T-SQL, Spark/Databricks, Redshift, DuckDB, MySQL, Oracle, Trino... |
| LLM | Qualquer SQL que o modelo conheça, inclusive dialetos que o `sqlglot` não lê |

Se o `sqlglot` não conseguir ler um statement, **só aquele trecho** fica sem regras. O relatório registra isso numa nota, e o LLM revisa o trecho do mesmo jeito. Informe sempre o `--dialect`: sem ele, sintaxes como `QUALIFY`, `TOP` ou crases do BigQuery podem não ser reconhecidas.

## Uso

```powershell
# instalação (uma vez)
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"

# revisar uma pasta (lê DEEPSEEK_API_KEY / ANTHROPIC_API_KEY do .env)
sql-reviewer review caminho/das/queries --dialect snowflake

# modo agente, mostrando cada passo
sql-reviewer review query.sql --mode agent -v

# só regras: grátis, sem chave, ideal como lint de CI
sql-reviewer review queries/ --no-llm

# relatório em Markdown ou JSON
sql-reviewer review queries/ -f markdown -o review.md
sql-reviewer review queries/ -f json

# escolher provedor e modelo
sql-reviewer review queries/ --provider anthropic --model claude-sonnet-5-5
```

**Exit code:** `1` se houver achado com severidade maior ou igual a `--fail-on` (padrão `error`), `0` caso contrário, `2` em erro de uso. Isso permite usar o comando como gate no CI.

## Configuração por projeto

Crie `.sql-reviewer.yaml` na pasta onde roda o comando, com só o que quiser mudar:

```yaml
dialect: bigquery
min_severity: warning
rules:
  disabled: [SR005]
exclude: ["legacy/**"]
```

Todas as opções, com comentários, estão em [`agents/sql_reviewer/config.yaml`](../agents/sql_reviewer/config.yaml).

## Regras determinísticas

| ID | Severidade | O que detecta |
|---|---|---|
| SR001 | warning | `SELECT *` e `t.*` (ignora `COUNT(*)` e `EXISTS (SELECT * ...)`) |
| SR002 | error/info | Join sem condição: `error` se for produto cartesiano real, `info` se a condição estiver no `WHERE` ou for um `CROSS JOIN` explícito. Ignora `UNNEST` e `LATERAL` |
| SR003 | error | `DELETE` ou `UPDATE` sem `WHERE` |
| SR004 | info | `ORDER BY` em subquery ou CTE sem `LIMIT` |
| SR005 | info | Função sobre coluna no filtro (`DATE(col) = ...`), que impede pruning |
| SR006 | warning | `NOT IN (SELECT ...)`, que retorna vazio se a subquery tiver `NULL` |
| SR007 | info | `LIKE '%...'` com curinga no início |

Para criar uma regra, escreva uma função `rule_xxx(stmt)` que faz `yield Hit(...)`, registre-a em `RULES` e adicione um teste em `tests/test_rules.py`.

## O que o LLM procura

Em ordem de prioridade (detalhes em [`prompt.md`](../agents/sql_reviewer/prompt.md)):

1. **correctness**: `LEFT JOIN` anulado por filtro no `WHERE`, divisão inteira, `BETWEEN` com timestamp.
2. **cardinality**: join 1:N antes de um `SUM`, `DISTINCT` escondendo duplicatas.
3. **null-handling**: `!=` que descarta `NULL`, `COUNT(col)` versus `COUNT(*)`.
4. **performance**: subquery correlacionada, CTE recalculada, falta de filtro de partição.
5. **security**: SQL concatenado, dados sensíveis expostos, prompt injection no arquivo.
6. **readability / maintainability**: só quando atrapalha de verdade.

## Workflow ou agent?

| | `workflow` (padrão) | `agent` |
|---|---|---|
| Chamadas ao LLM | 1 por arquivo | 1 a 8 por arquivo |
| Custo nos evals | ~20 mil tokens | ~58 mil tokens |
| Enxerga outros arquivos? | Não | Sim: `list_files`, `read_file`, `find_table_definition`, `analyze_sql_file`, `run_static_rules` |
| Quando usar | Dia a dia, CI | Revisões profundas, em que joins dependem de tabelas definidas em outros arquivos |

No modo agent, o modelo só lê arquivos **dentro da pasta revisada** (sandbox), e só arquivos `.sql`.

## Custos e privacidade

- Só o conteúdo dos arquivos revisados vai para o provedor. No modo agent, vão também os arquivos que o modelo decidir ler, sempre dentro da pasta.
- A **DeepSeek** processa os dados na China. Para código da empresa, confirme a política interna, ou use `--provider anthropic`, ou `--no-llm`.
- Limites de custo ficam em `limits:` na config.
