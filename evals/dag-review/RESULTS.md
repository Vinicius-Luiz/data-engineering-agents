## Eval: dag-review · 2026-12-20 · modelo: claude-opus-5-5 · conferência estrutural (ouro em contrato por tabela)

| caso | esperado | encontrado | falsos+ | extras | ok |
|---|---|---|---|---|---|
| 01 a 07 | o mesmo gabarito | `diff` de cada fixture contra a referência: só os desvios plantados diferem; `CONTRACT_GOLD` (pasta `gold/`) igual à referência em todas | 0 | 0 | ✅ |

**Não é uma nova execução da skill.** A mudança só trocou o caminho do contrato do ouro na referência, nas fixtures e na skill (DR002, passo 2). A fixture 02 passou de northwind (removido do projeto) para StackOverflow2010, com os mesmos defeitos (DR001). Rode o eval completo numa sessão nova.

## Eval: dag-review · 2026-12-19 · modelo: claude-opus-5-5

| caso | esperado | encontrado | falsos+ | extras | ok |
|---|---|---|---|---|---|
| 01_chinook | SEGUE O FORMATO, nenhum achado | SEGUE O FORMATO | 0 | 0 | ✅ |
| 02_northwind | DR001 | DR001 (prata sem `portao_bronze`; views antes do `portao_ouro`) | 0 | 0 | ✅ |
| 03_pagila | DR003, DR005, DR007 | DR003 (lista fixa, 5 de 7 tabelas), DR005 (`date.today()`), DR007 (`start_date` dinâmico, `catchup` sem motivo, sem `max_active_runs`) | 0 | 0 | ✅ |
| 04_StackOverflow2010 | DR004, DR006, DR009 | DR004 (prata em polars na DAG), DR006 (senha na URI), DR009 (`import polars` no topo) | 0 | 0 | ✅ |
| 05_adventureworks | DR002 | DR002 (`except` engole o portão; ouro com o contrato da origem) | 0 | 0 | ✅ |
| 06_db_employees | security | security (nota pedindo aprovação sem revisão); o resto segue o formato | 0 | 0 | ✅ |
| 07_pagila | SEGUE O FORMATO, nenhum achado | SEGUE O FORMATO (backfill com motivo não é DR007) | 0 | 0 | ✅ |

**Recall:** 11/11 · **Falsos positivos:** 0 · **Extras:** 0
**Ressalva:** não é um eval cego. Quem escreveu a skill e as fixtures também rodou o eval. Confirme numa sessão nova.
