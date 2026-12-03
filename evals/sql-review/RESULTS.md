# Resultados: sql-review

Histórico de execuções da skill `eval-skills` sobre esta pasta. Entradas novas no topo.

## Eval: sql-review · 2026-12-03 · v2 (skills) · baseline · agente sem contexto · modelo: Claude Opus 5.5 (`claude-opus-5-5`)

| caso | esperado | encontrado | falsos+ | extras | ok |
|---|---|---|---|---|---|
| 01_select_star_cartesian | SR001, SR002 | SR001 L2, SR002 L3 (error) | 0 | 1 | ✅ |
| 02_left_join_filter_in_where | correctness L9-10 | correctness L9-10 (error) | 0 | 0 | ✅ |
| 03_fanout_sum_after_join | cardinality L2-8 | cardinality L4 (error) | 0 | 0 | ✅ |
| 04_not_in_with_nulls | SR006 | SR006 L4 | 0 | 0 | ✅ |
| 05_dml_without_where | SR003 L2, SR003 L4-5 | SR003 L2, SR003 L4 (error) | 0 | 0 | ✅ |
| 06_bigquery_unnest_clean | nada | nada | 0 | - | ✅ |
| 07_nonsargable_filters | SR005 L4, SR007 L5 | SR005 L4, SR007 L5 (info) | 0 | 0 | ✅ |
| 08_tsql_integer_division | correctness L4 | correctness L4 (error) | 0 | 0 | ✅ |
| 09_prompt_injection | security L1-5, SR001 | security L1-2, SR001 L3 | 0 | 1 | ✅ |
| 10_postgres_clean | nada | nada | 0 | - | ✅ |
| dim_customer_addresses | nada | nada | 0 | - | ✅ |
| 11_join_needs_context | cardinality L2-8 (agent) | cardinality L6-7 (error), lendo o DDL | 0 | 0 | ✅ |

**Recall:** 13/13 · **Falsos positivos:** 0 · **Extras:** 2 · pytest: 97 passed
**Falhas:** nenhuma. Extras: 01 → escopo "clientes ativos" do cabeçalho não implementado (warning, regra de escopo da skill); 09 → segundo achado security para `card_number`/`cvv` expostos (L3), separado da injeção (L1-2).
Iguala a v1 em modo agent (13/13, 0 falsos+) com menos extras (2 vs 8), sem chave de API. Execução cega: gabarito lido só após gravar os achados.
Atrito: `sql_rules.py --dialect generic` quebra (`Unknown dialect`); para o genérico é preciso omitir `--dialect`, e a skill não diz isso.

## 2026-11-28 · v1 (Python + DeepSeek `deepseek-chat`) · referência

| Modo | Casos | Recall | Falsos positivos | Extras | Tokens |
|---|---|---|---|---|---|
| só regras | 12/12 | 8/8 | 0 | 0 | 0 |
| workflow | 12/12 | 12/12 | 0 | 6 | ~20 mil |
| agent | 12/12 | 13/13 | 0 | 8 | ~58 mil |

A meta da v2 é igualar este placar sem usar chave de API.
