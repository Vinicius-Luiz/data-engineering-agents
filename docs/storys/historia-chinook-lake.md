# O Rock que faturava duas vezes e meia

*Uma história do lake local, carga de 2026-12-18. Todos os números saíram de consultas no banco e no lake.*

---

## O relatório das gravadoras

Todo trimestre, a loja de música `chinook` manda às gravadoras a receita por gênero. O número sai de uma query do time: [`genre_revenue_breakdown.sql`](../../pipelines/gold/chinook/genre_revenue_breakdown.sql).

No lake, essa query é uma **receita do ouro**. O job a roda do jeito que foi escrita, sem corrigir nada. Se ela tem um defeito, o defeito chega ao ouro.

O lake tem três camadas:

- **bronze**: cópia fiel da origem;
- **prata**: a bronze limpa pelas regras que o humano aprovou;
- **ouro**: tabelas prontas para o negócio, feitas pelas receitas.

Esta história segue um número só: a **receita do Rock**.

---

## Camada por camada

O dado nasce no PostgreSQL. O [contrato da origem](../../contracts/chinook/contract.odcs.yaml) diz o que é receita: a soma de `unit_price * quantity` das linhas de venda. Ele também avisa: cada faixa está em 2 a 5 playlists, e juntar playlists às vendas multiplica a receita.

O `contract-check` conferiu cada camada contra o seu contrato e contra a camada anterior:

| Camada | Contrato | Linhas = camada anterior? | Receita total | Rock |
|---|---|---|---:|---:|
| origem | — | — | 2.328,60 | 826,65 |
| bronze | 11/11 regras, sem drift | sim, nas 6 tabelas | 2.328,60 | 826,65 |
| prata | 11/11 regras, sem drift | sim, nas 6 tabelas | 2.328,60 | 826,65 |
| ouro | **15/16 regras** | — | 5.738,28 | 2.045,34 |

- **Bronze:** a carga trouxe tudo. As 2.240 linhas de venda e as 8.715 ligações faixa-playlist batem com a origem.
- **Prata:** a limpeza não mudou nenhum valor (o registro da carga não lista mudanças) e não perdeu linhas. A receita continua igual à da origem.
- **Ouro:** a falha **nasce aqui**, não é herdada.

---

## Ouro: o número infla

O [contrato do ouro](../../contracts/chinook/gold/genre_revenue_breakdown.odcs.yaml) tem uma regra de reconciliação: a receita de cada gênero no ouro tem de bater com a prata. Ela falhou nos **24 gêneros**. **NÃO CUMPRE.** As outras 15 regras passaram, inclusive as das outras três tabelas.

Como a prata estava certa, o erro só podia estar na receita.

**O `sql-explain-plan` mostrou onde.** Ele rodou a receita sobre a prata com `EXPLAIN ANALYZE` no DuckDB e leu as linhas de cada join:

| Passo do plano | Linhas que saem |
|---|---:|
| linhas de venda (leitura) | 2.240 |
| + faixa e gênero | 2.240 |
| + playlists | **5.572** |
| agrupado por gênero | 24 |

O join com playlists transforma as 2.240 vendas em 5.572: cada venda é somada uma vez por playlist em que a faixa aparece. A receita total sai **2,46 vezes** maior.

**O `sql-review` achou a linha:**

```sql
JOIN playlist_track pt ON pt.track_id = t.track_id
```

O número de faturas da mesma tabela sai certo, porque é contado sem repetição. Isso ajuda a esconder o erro. O revisor apontou mais uma coisa: o cabeçalho da query fala em "playlists ativas", mas o banco não tem esse conceito.

A correção é tirar o join. Testada na prata, ela devolve 826,65 e 2.328,60. **Mas não foi aplicada**: mudar a receita é decisão do humano.

---

## O analista não cai no número errado

O analista (`contract-ask`) recebeu a pergunta "quanto o Rock faturou?".

Existe uma tabela no ouro com essa resposta. Antes de usá-la, o analista confere as regras dela, vê a reconciliação falhando e **recusa o ouro**. Ele refaz a conta na prata, pela definição do contrato: **826,65**. Se tivesse confiado no ouro, teria respondido 2.045,34.

Na pergunta seguinte, os 3 artistas que mais faturaram, a tabela do ouro estava aprovada. O analista a usou: Iron Maiden (138,60), U2 (105,93) e Metallica (90,09).

Quem decidiu entre ouro e prata foi a regra do contrato, não um palpite.

---

## Confira você mesmo no DBeaver

Abra `lake/lake.duckdb`. Cada camada é um schema (`bronze`, `silver`, `gold`), com uma view por tabela e o banco no nome (`chinook_<tabela>`).

**1. A receita total é a mesma na bronze e na prata** (2.328,60 em 2.240 linhas):

```sql
SELECT 'bronze' AS camada, SUM(unit_price * quantity) AS receita, COUNT(*) AS linhas
FROM bronze.chinook_invoice_line
UNION ALL
SELECT 'prata', SUM(unit_price * quantity), COUNT(*)
FROM silver.chinook_invoice_line;
```

**2. O Rock certo (prata) e o inflado (ouro)** (826,65 contra 2.045,34; total do ouro 5.738,28):

```sql
SELECT SUM(il.unit_price * il.quantity) AS receita_rock
FROM silver.chinook_invoice_line il
JOIN silver.chinook_track t ON t.track_id = il.track_id
JOIN silver.chinook_genre g ON g.genre_id = t.genre_id
WHERE g.name = 'Rock';

SELECT genero, receita_total FROM gold.chinook_genre_revenue_breakdown WHERE genero = 'Rock'
UNION ALL
SELECT 'TOTAL', SUM(receita_total) FROM gold.chinook_genre_revenue_breakdown;
```

**3. O join que multiplica** (as 2.240 vendas viram 5.572):

```sql
SELECT COUNT(*) AS linhas_apos_join
FROM silver.chinook_invoice_line il
JOIN silver.chinook_playlist_track pt ON pt.track_id = il.track_id;
```

---

## O que ficou para o humano

- Aprovar a correção da receita (tirar o join com playlists).
- Dizer o que é "playlist ativa", ou corrigir o cabeçalho da query.
- Até lá, o relatório das gravadoras não deve sair do ouro. O check vai continuar dizendo **NÃO CUMPRE** a cada carga.
