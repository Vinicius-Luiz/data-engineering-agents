# Resultados: contract-check

Histórico de execuções sobre esta pasta. Entradas novas no topo.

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

## Eval: contract-check (camada bronze) · 2026-12-18 · modelo: Claude Opus 5.5 (claude-opus-5-5) · seção nova · agente sem contexto

| caso | esperado | encontrado | falsos+ | extras | ok |
|---|---|---|---|---|---|
| `bronze_real_cumpre` | CUMPRE · 0 drift · 0 regras · 0 completude | CUMPRE · 21/21 regras · 5/5 tabelas iguais à origem | 0 | 0 | sim |
| `bronze_chinook_quebrada` | NÃO CUMPRE · 2 drift · 1 regra · 2 completude | os 5: coluna removida, tipo perdido, 3 títulos nulos só na bronze, 2168×2240 e 12005×8715 | 0 | 0 | sim |

**Recall:** 5/5 · **Falsos positivos:** 0 · **Extras:** 0
**Falhas:** nenhuma. A tabela limpa com duas cargas (`artist`) não gerou achado; o agente provou que as 72 linhas que faltam são anteriores ao `loaded_at` (carga, não crescimento da origem).
- Esclarecido na skill depois desta execução: `-Lake`, como provar crescimento da origem, qual check rodar na origem e o cabeçalho do relatório.

