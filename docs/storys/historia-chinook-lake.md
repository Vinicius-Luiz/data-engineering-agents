# O Rock que faturava duas vezes e meia

*Uma história do lake local, em 2026-12-18: o número de receita por gênero que a loja de música `chinook` manda às gravadoras, acompanhado da origem até o ouro. Todos os números saíram de consultas rodadas nesse dia, no banco e no lake.*

---

## Prólogo: o relatório das gravadoras

Todo trimestre, a loja manda às gravadoras um relatório de receita por gênero. Ele sai de uma query curta, escrita pelo time: [`genre_revenue_breakdown.sql`](../../pipelines/gold/chinook/genre_revenue_breakdown.sql). O cabeçalho promete "receita total por gênero musical, considerando faixas em playlists ativas".

No lake, essa query é uma **receita do ouro**: o job [`gold_build.py`](../../pipelines/gold_build.py) a roda do jeito que o time escreveu, sobre a prata. Ninguém a corrige no caminho. Se ela tem um defeito, o defeito chega ao ouro, e o trabalho dos agentes é mostrar isso antes que o número chegue às gravadoras.

Esta história segue um número só, a **receita do Rock**, camada por camada.

---

## Capítulo 1: a origem

O dado nasce no PostgreSQL, banco `chinook`. O contrato da origem ([`contract.odcs.yaml`](../../contracts/chinook/contract.odcs.yaml), ainda em `draft`) cobre as 6 tabelas que as queries leem e diz o que é receita: a soma de `unit_price * quantity` das linhas de venda.

O `contract-check` conferiu o banco contra o contrato ([`check.md`](../../reports/chinook/check.md#origem)): nenhuma coluna fora do lugar, as 6 chaves primárias e os 5 relacionamentos presentes, 5 de 5 regras passando. **CUMPRE.**

Na origem, a loja inteira faturou **2.328,60** em 2.240 linhas de venda, e o Rock, **826,65**. O contrato também deixa um aviso que vai importar mais adiante: cada faixa está em 2 a 5 playlists, e "juntar playlist_track a vendas multiplica a receita".

---

## Capítulo 2: bronze, a cópia fiel

O job [`bronze_load.py`](../../pipelines/bronze_load.py) copiou as 6 tabelas para Parquet, uma por execução, sem mudar nada.

O mesmo contrato conferiu a bronze ([`check.md`](../../reports/chinook/check.md#bronze)): 11 de 11 regras (as 5 do contrato e uma de colunas obrigatórias por tabela) e as 6 tabelas com exatamente as linhas da origem, de 275 artistas a 8.715 pares playlist-faixa, sem chave repetida. **CUMPRE.** O Rock na bronze: **826,65**.

---

## Capítulo 3: prata, o padrão que o humano aprovou

O job [`silver_transform.py`](../../pipelines/silver_transform.py) limpa a bronze pelas regras do [padrão do lake](../padrao-lake.md): tirar espaços das pontas, texto vazio vira nulo, fuso vira UTC. O agente propôs essas regras com evidência; o humano aprovou; o job só aplica.

No `chinook`, não havia o que limpar: o registro da carga diz que **0 valores** mudaram nas 6 tabelas. A prata tem as mesmas linhas da bronze e passa nas mesmas 11 regras ([`check.md`](../../reports/chinook/check.md#prata)). **CUMPRE.** O Rock na prata: **826,65**.

Até aqui, o número está certo em todas as camadas.

---

## Capítulo 4: ouro, onde o número dobra

O `gold_build.py` rodou as 4 receitas do `chinook` e gerou as 4 tabelas. Nenhuma foi barrada pelo portão de regras do job: o defeito desta não é do tipo que uma regra fixa enxerga.

A tabela `gold.genre_revenue_breakdown` saiu com o Rock em **2.045,34**, numa receita total de **5.738,28**. A loja faturou 2.328,60.

**O `contract-check` viu.** O contrato do ouro ([`contract-gold.odcs.yaml`](../../contracts/chinook/contract-gold.odcs.yaml)) tem uma regra de reconciliação: a receita de cada gênero no ouro tem de ser igual à receita das linhas de venda do gênero na prata. Ela falhou nos **24 de 24 gêneros** ([`check.md`](../../reports/chinook/check.md#ouro)). **NÃO CUMPRE**, 15 de 16 regras. As outras três tabelas do ouro (top artistas, artistas sem venda, faixas sem venda) passaram em tudo. Como origem, bronze e prata estavam certas, a falha só podia ter nascido na receita.

**O `sql-review` explicou** ([`review.md`](../../reports/chinook/review.md)). A query junta `playlist_track` às vendas. Como cada faixa está em 2 a 5 playlists, cada venda é somada uma vez por playlist: as 2.240 linhas de venda viram 5.572. A receita sai **2,46 vezes** maior no total, e de 2,00 a 4,59 vezes por gênero (Classical é o pior). O número de faturas sai certo, porque é contado com `DISTINCT`, e isso ajuda a esconder o erro.

O revisor achou ainda um segundo problema, que não é de SQL: o cabeçalho fala em "playlists ativas", mas o banco não tem esse conceito. A tabela de playlists só tem id e nome.

A correção sugerida é tirar o join. Testada na prata, ela devolve o Rock em 826,65 e o total em 2.328,60. **Mas ela não foi aplicada.** A receita continua como o time escreveu até um humano aprovar a mudança e decidir o que "playlist ativa" quer dizer (ou se o cabeçalho está errado). O revisor também deixou dois avisos menores: um `SELECT *` na auditoria de faixas e um `NOT IN` que hoje é seguro porque `album.artist_id` nunca é nulo.

---

## Capítulo 5: o analista não cai no número errado

Com o ouro parcialmente reprovado, o analista ([`contract-ask`](../../.claude/skills/contract-ask/SKILL.md)) recebeu duas perguntas ([`answers.md`](../../reports/chinook/answers.md)).

**"Quanto o Rock faturou?"** Existe uma tabela no ouro com exatamente essa medida. O analista confere as regras dela antes de usar, vê `receita_por_genero` falhando e **recusa o ouro**. Refaz a conta na prata, pela definição do contrato: **826,65**, em 835 linhas de venda e 216 faturas, 35,5% da receita da loja. Como prova, refaz por outro caminho (sem join, por lista de faixas) e confere que a soma dos gêneros dá os 2.328,60 do total. Se tivesse confiado no ouro, teria respondido 2.045,34.

**"Quais os 3 artistas que mais faturaram?"** Aqui o ouro está aprovado: a reconciliação de `gold.top_artists_revenue` com a prata passa. O analista lê da tabela pronta: **Iron Maiden (138,60), U2 (105,93) e Metallica (90,09)**. E não confia cegamente: refaz o ranking na prata com uma consulta própria, e os números batem.

O mesmo analista, no mesmo dia, usou o ouro numa pergunta e o recusou na outra. A diferença não foi palpite: foi uma regra passando ou falhando.

---

## Epílogo: cada um no seu lugar

| Quem | O que fez nesta história |
|---|---|
| `pipelines/` | carregou a bronze, limpou a prata e rodou as receitas do ouro como foram escritas, sem decidir nada |
| `contract-check` | conferiu as 4 camadas: origem, bronze e prata cumprem; o ouro não, por causa da receita |
| `sql-review` | achou o join que multiplica a receita e sugeriu a correção, sem aplicá-la |
| `contract-ask` | recusou a tabela reprovada e respondeu pela prata; usou a aprovada, com prova |
| o humano | decide: aprovar a correção da receita e dizer o que é "playlist ativa" |

Até essa decisão, o relatório das gravadoras não deve sair de `gold.genre_revenue_breakdown`. O check vai continuar dizendo **NÃO CUMPRE** a cada carga.

---

## Bastidores: como esta história foi produzida

- Tudo foi refeito do zero em 2026-12-18, por um agente sem contexto anterior do projeto, que só leu o `AGENTS.md`, o `ROUTE.md`, o README, o padrão do lake e as skills que ia usar.
- Os jobs rodaram de novo: bronze e prata das 6 tabelas (com o contrato da origem) e as 4 receitas do ouro. Todas as camadas têm `load_date` 2026-12-18.
- `contract-check` nas 4 camadas, com o SQL gerado pelo [`contract_compile.py`](../../tools/contract_compile.py) (na origem, PostgreSQL; no lake, DuckDB). `sql-review` nas 4 receitas, com as regras determinísticas e o schema da origem. `contract-ask` para as duas perguntas, cada uma com uma prova independente.
- Cada número desta página saiu de uma consulta desse dia e foi conferido de novo em outra camada ou por outro caminho (Rock e total na origem, na prata e no ouro; o ranking no ouro, na prata e na origem).
- Um tropeço: a skill `sql-review` manda compilar as receitas com `EXPLAIN` sobre a prata pelo `tools/db.ps1`, mas as receitas usam nomes sem schema (`artist`, não `public.artist`) e o `db.ps1` não os resolve como o `gold_build.py` faz. A compilação foi conferida pela própria execução do job e pelo `EXPLAIN` no PostgreSQL.
- Nenhuma receita, contrato, job ou skill foi alterado. Os produtos estão em [`reports/chinook/`](../../reports/chinook/).
