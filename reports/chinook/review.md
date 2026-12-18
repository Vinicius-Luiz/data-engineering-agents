## SQL Review: pipelines/gold/chinook (duckdb) · 2026-12-18
4 arquivo(s) · 🔴 1 erro(s) · 🟡 2 aviso(s) · 🔵 1 info · schema: consultado no PostgreSQL `chinook` (origem) e na prata do lake · contrato: [`contract.odcs.yaml`](../../contracts/chinook/contract.odcs.yaml) v0.1.0 (draft, ainda não aprovado)

As 4 receitas compilam: rodaram no `gold_build.py` sobre a prata de 2026-12-18 e passam no `EXPLAIN` do PostgreSQL de origem. As correções abaixo são **sugestões para o humano**: a receita em `pipelines/gold/` só muda com aprovação.

### 🔴 `genre_revenue_breakdown.sql:9` · cardinality
O `JOIN playlist_track` multiplica cada venda pelo número de playlists em que a faixa está, e o `SUM(il.unit_price * il.quantity)` soma a mesma linha de venda 2 a 5 vezes. A PK de `playlist_track` é `(playlist_id, track_id)`: `track_id` não é único desse lado. O contrato avisa: "juntar playlist_track a vendas multiplica a receita".
**Evidência:** todas as 3.503 faixas estão em 2 a 5 das 14 playlists com faixas; as 2.240 linhas de venda viram 5.572 linhas depois do join. A receita somada dos gêneros dá **5.738,28**, contra **2.328,60** de receita real (soma das linhas de venda, igual à soma de `invoice.total`): **2,46 vezes**. O Rock aparece com 2.045,34; o certo é **826,65**. O `total_faturas` sai certo porque é `COUNT(DISTINCT)`, e isso disfarça o erro. No ouro, a regra `receita_por_genero` falha nos 24 gêneros ([`check.md`](check.md#ouro)).
**Sugestão:** tirar o join, que não filtra nada (toda faixa está em alguma playlist). Validada na prata: Rock 826,65, soma 2.328,60, 24 gêneros.
```sql
SELECT
    g.name                           AS genero,
    SUM(il.unit_price * il.quantity) AS receita_total,
    COUNT(DISTINCT il.invoice_id)    AS total_faturas
FROM genre         g
JOIN track         t  ON t.genre_id   = g.genre_id
JOIN invoice_line  il ON il.track_id  = t.track_id
GROUP BY g.name
ORDER BY receita_total DESC;
```
Se o negócio precisar mesmo restringir a faixas de certas playlists, o filtro é um `WHERE EXISTS (SELECT 1 FROM playlist_track pt WHERE pt.track_id = t.track_id AND ...)`, que filtra sem multiplicar (veja o próximo achado).

### 🟡 `genre_revenue_breakdown.sql:1` · correctness
O cabeçalho promete receita "considerando faixas em playlists ativas", mas a query não aplica filtro de playlist ativa, e não há como aplicar: `playlist` só tem `playlist_id` e `name`, e o contrato registra que "não existe atributo de playlist 'ativa'". O relatório às gravadoras diz respeitar um recorte que ninguém definiu.
**Sugestão:** o dono do relatório decide: (a) o recorte não existe e o cabeçalho passa a dizer "receita total por gênero"; ou (b) define quais playlists contam, e o filtro entra como `EXISTS`. Até a decisão, a query corrigida acima equivale à opção (a).

### 🔵 `artists_catalog_coverage.sql:6` · SR006
NOT IN com subquery: um único NULL na subquery faz a query retornar zero linhas, sem erro.
**Evidência:** rebaixado de `warning` para `info`: `album.artist_id` é `NOT NULL` na origem (e `required` no contrato; 0 nulos na prata, regra `obrigatorias.album`). Hoje o resultado está certo: 110 artistas sem venda, e a reconciliação `artista_listado_sem_venda` passa.
**Sugestão:** Use NOT EXISTS ou filtre NULLs na subquery (protege se a prata um dia trouxer um `artist_id` nulo, já que Parquet não guarda a restrição).

### 🟡 `unsold_tracks_audit.sql:4` · SR001
SELECT * traz todas as colunas: quebra quando a origem muda e, em bancos colunares, lê colunas que ninguém usa.
**Evidência:** no ouro, `t.*` herda as 9 colunas que a prata tem hoje; uma coluna nova no contrato da origem muda o schema de `gold.unsold_tracks_audit` sem ninguém editar a receita.
**Sugestão:** Liste explicitamente as colunas necessárias (`t.track_id, t.name, t.album_id, t.media_type_id, t.genre_id, t.composer, t.milliseconds, t.bytes, t.unit_price`, as que o contrato do ouro declara).

**Notas:**
- `top_artists_revenue.sql`: sem achados. O join é feito depois de agregar por faixa, então não multiplica; a receita de cada artista bate com a prata (regra `receita_por_artista`). `DENSE_RANK` com `LIMIT 10` poderia cortar um empate na 10ª posição, mas hoje não há empate (Eric Clapton 39,60 em 10º, R.E.M. 38,61 em 11º): não apontado.
- "relatório trimestral" no cabeçalho do `genre_revenue_breakdown.sql` é a cadência de publicação, não um período dos dados: não apontado. Note que a tabela cobre todo o histórico (faturas de 2021 a 2025, segundo o contrato), não um trimestre; se o relatório precisa de um trimestre, o recorte é do consumidor ou de uma receita nova.
- O `EXPLAIN` sobre a prata pelo `tools/db.ps1 -Engine duckdb -Layer silver` falhou com `Table with name artist does not exist`: as receitas usam nomes sem schema, e o `db.ps1` não põe os schemas da prata no `search_path` (o `gold_build.py` põe). A compilação foi conferida pela execução do `gold_build.py` e pelo `EXPLAIN` no PostgreSQL.
