# Resultados: contract-check

Histórico de execuções sobre esta pasta. Entradas novas no topo.

## Eval: contract-check · 2026-12-03 · modelo: Claude Opus 5.5 (claude-opus-5-5) · skill com tools/contract_compile.py · agente sem contexto

| caso | esperado | encontrado | falsos+ | extras | ok |
|---|---|---|---|---|---|
| `contrato_real_cumpre` | CUMPRE · 0 drift · 0 regras falhando | CUMPRE · 0 · 0 (16/16 regras) | 0 | 0 | sim |
| `contrato_divergente_nao_cumpre` | NÃO CUMPRE · 7 drift · 2 regras | NÃO CUMPRE · 7 · 2 (11/13 regras) | 0 | 0 | sim |

**Recall:** 9/9 (+ 2/2 vereditos) · **Falsos positivos:** 0 · **Extras:** 0
**Falhas:** nenhuma. Execução cega (relatório gravado antes de abrir o gabarito); o compilador aceitou os dois contratos e devolveu os 5 drifts de coluna e as 2 regras falhando.
- Chaves (6 e 7) vieram do passo 2 da skill com a consulta de constraints do `db-explore-schema`: confirma a ressalva da execução anterior numa sessão sem contexto.
- Ressalva: a fixture traz comentários `# PLANTADO n` que revelam as divergências a quem lê o contrato; o eval não fica de todo cego. Sugestão: tirar os comentários da fixture e deixá-los só no `expected.yaml`.
- `TIPO_MUDOU number -> integer` foi reportado como `error` porque o compilador assim o classifica; é discutível (integer é subtipo de number), mas o gabarito concorda.

## 2026-12-02 · versão inicial da skill

| caso | veredito esperado | veredito obtido | achados esperados | encontrados | falsos+ |
|---|---|---|---|---|---|
| `contrato_real_cumpre` | CUMPRE | CUMPRE | 0 | 0 | 0 |
| `contrato_divergente_nao_cumpre` | NÃO CUMPRE | NÃO CUMPRE | 9 | **9** | 0 |

**Como foi pego cada problema plantado:**
- **1 a 5 (colunas):** a consulta de drift do passo 2 devolveu exatamente as 5 linhas (`COLUNA_REMOVIDA`, `TIPO_MUDOU: number -> integer`, `FICOU_NULLABLE`, `TAMANHO_MUDOU: 20 -> 14`, `COLUNA_NOVA`). É determinístico: o banco faz a comparação.
- **6 e 7 (chaves):** comparação do passo 3 entre o contrato e a lista de PK/FK do catálogo. A PK real de `salary` é `(employee_id, from_date)`, e não existe FK `title -> department`. **Ressalva:** este passo depende do julgamento do LLM, e quem pontuou conhecia o gabarito. Confirme numa sessão nova.
- **8 e 9 (regras):** `salario_teto` deu 36 (esperado 0) e `contratacao_ate_1999` deu 16 (esperado 0). As 11 regras reais continuaram passando.

**Ressalva geral:** a transcrição do YAML para as consultas foi feita com um gerador descartável que segue a skill. A paridade com a transcrição manual foi conferida no `db_employees`. Numa sessão nova, o LLM faz essa transcrição sozinho.
