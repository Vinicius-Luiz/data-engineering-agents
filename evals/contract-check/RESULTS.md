# Resultados: contract-check

Histórico de execuções sobre esta pasta. Entradas novas no topo.

## Eval: contract-check · 2026-12-19 · modelo: Claude Opus 5.5 (claude-opus-5-5) · seção do lake enxugada (896 → ~680 palavras, regras de origem numa tabela) · agentes sem contexto

| caso | esperado | antes | depois | ok |
|---|---|---|---|---|
| `contrato_real_cumpre` | CUMPRE | CUMPRE 17/17 | CUMPRE 17/17 | sim |
| `contrato_divergente_nao_cumpre` | 9 itens | 9/9 | 9/9 | sim |
| `bronze_real_cumpre` | CUMPRE | CUMPRE 22/22 | CUMPRE 22/22 | sim |
| `bronze_chinook_quebrada` | 5 itens | 5/5 | 4/5 → 5/5 | sim |
| `prata_chinook_quebrada` | 6 itens | 6/6 | 6/6 | sim |
| `ouro_chinook_quebrado` | 3 itens | 3/3 | 3/3 | sim |

**Recall:** 23/23 antes · 22/23 na 1ª rodada depois · 23/23 depois da correção · **Falsos positivos:** 0
- A 1ª rodada perdeu `invoice_line` CARGA_INCOMPLETA: o enxugamento tirou a exigência de data posterior ao `loaded_at` para aceitar "a origem cresceu". A regra voltou, mais explícita (id acima do máximo não basta); bronze e prata refeitos por outro agente: 11/11.
- Também da rodada: índice único conta como `unique` (evitava um falso `warning` no db_employees) e os códigos `PK_DIFERENTE`/`FK_AUSENTE` ficaram fixos.

## Eval: contract-check (camadas do lake) · 2026-12-18 · modelo: Claude Opus 5.5 (claude-opus-5-5) · estrutura nova (contracts/, reports/, ouro das queries originais, portão no gold_build) e skill nova (tabela ausente no ouro, review.md, check.md único) · agente sem contexto

| caso | esperado | encontrado | falsos+ | extras | ok |
|---|---|---|---|---|---|
| `prata_chinook_quebrada` | NÃO CUMPRE · 6 itens com origem | os 6, com origem certa: genre.name, milliseconds e playlist_track (regra 9) herdados; album herdado; track.name só na prata (`changes` vazio → silver_transform.py); artist 270×275 | 0 | 0 | sim |
| `ouro_chinook_quebrado` | NÃO CUMPRE · 3 itens | os 3: posicao removida, receita_por_genero 24/24 (receita culpada, achado do review.md apontado), track_id 7 repetido | 0 | 0 | sim |

**Recall:** 9/9 · **Falsos positivos:** 0 · **Extras:** 0
**Falhas:** nenhuma. Execução cega (relatórios gravados em `$env:TEMP` antes de abrir o gabarito). invoice_line (2168 nas duas camadas) não foi culpada e obrigatorias.playlist_track ficou "não medida".
- Lacuna da skill: drift ou grão quebrado no ouro que a receita **não** explica (a receita atual produz `posicao` e o anti-join não repete faixa) não tem origem definida; o agente atribuiu ao build (`gold_build.py`), por exclusão.
- `--exclude` foi preciso também para coluna ausente herdada (`public.genre.name`) na prata; a skill cita, mas só no passo 1.

## Eval: contract-check (camadas do lake) · 2026-12-18 · modelo: Claude Opus 5.5 (claude-opus-5-5) · prata e ouro · agente sem contexto

| caso | esperado | encontrado | falsos+ | extras | ok |
|---|---|---|---|---|---|
| `bronze_real_cumpre` | CUMPRE | CUMPRE · 21/21 · 5/5 tabelas | 0 | 0 | sim |
| `bronze_chinook_quebrada` | NÃO CUMPRE · 5 itens | os 5 | 0 | 0 | sim |
| `prata_chinook_quebrada` | NÃO CUMPRE · 6 itens com origem | 1ª rodada 5/6 (tabela ausente culpou a prata); depois da correção, 6/6 | 0 | 0 | sim |
| `ouro_chinook_quebrado` | NÃO CUMPRE · 3 itens | os 3: coluna perdida, receita 3.409,68 acima da prata (receita culpada), grão repetido | 0 | 0 | sim |

**Recall:** 14/14 (13/14 antes da correção) · **Falsos positivos:** 0 · **Extras:** 0
- A primeira rodada achou a lacuna: tabela que falta na prata porque a regra 9 parou a task (PK duplicada na bronze) é herdada. A skill ganhou `TABELA_AUSENTE` e a regra; o caso foi refeito por outro agente sem contexto.
- Também da rodada: tabela ou coluna ausente quebrava a consulta de qualidade inteira. Virou `--exclude` no compilador (teste em `tests/test_contract_compile.py`).
