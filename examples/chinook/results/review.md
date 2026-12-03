## SQL Review: examples/chinook (postgres) · 2026-12-03
4 arquivo(s) · 🔴 1 erro(s) · 🟡 1 aviso(s) · 🔵 1 info · schema: consultado em banco chinook (PostgreSQL 16) · contrato: `chinook-vendas-catalogo` v0.1.0 (draft, ainda não aprovado)

As 4 queries compilam (`EXPLAIN` no banco real).

### 🔵 `artists_catalog_coverage.sql:6` · SR006
NOT IN com subquery: um único NULL na subquery faz a query retornar zero linhas, sem erro.
**Evidência:** rebaixado de `warning` para `info`: `album.artist_id` é `NOT NULL` e a subquery só usa `JOIN` interno, então não há como vir NULL. Hoje a query devolve 110 artistas (71 deles sem nenhum álbum), o que bate com a intenção do cabeçalho.
**Sugestão:** Use NOT EXISTS ou filtre NULLs na subquery (robustez se o schema mudar).

### 🔴 `genre_revenue_breakdown.sql:10` · cardinality
O `JOIN playlist_track` é 1:N por faixa (PK `(playlist_id, track_id)`): cada faixa está em 2 a 5 playlists (todas as 3503 faixas), então cada linha de venda é somada uma vez por playlist. Resultado: receita total de **5.738,28** contra **2.328,60** reais (2,46x); Rock sai com 2.045,34 contra 826,65. O contrato (draft) registra que "juntar playlist_track a vendas multiplica a receita". O cabeçalho pede "faixas em playlists ativas", mas `playlist` não tem atributo de atividade (só `playlist_id`, `name`), então o join não filtra nada: toda faixa está em alguma playlist. `COUNT(DISTINCT il.invoice_id)` não é afetado.
**Sugestão:** troque o join por um semi-join (e defina com o dono o que é playlist "ativa"):
```sql
SELECT g.name AS genero,
       SUM(il.unit_price * il.quantity) AS receita_total,
       COUNT(DISTINCT il.invoice_id)    AS total_faturas
FROM genre g
JOIN track t         ON t.genre_id  = g.genre_id
JOIN invoice_line il ON il.track_id = t.track_id
WHERE EXISTS (SELECT 1 FROM playlist_track pt WHERE pt.track_id = t.track_id)
GROUP BY g.name
ORDER BY receita_total DESC;
```

### 🟡 `unsold_tracks_audit.sql:4` · SR001
SELECT * traz todas as colunas: quebra quando a origem muda e, em bancos colunares, lê colunas que ninguém usa.
**Sugestão:** Liste explicitamente as colunas necessárias (ex.: `t.track_id, t.name, t.album_id, t.genre_id, t.unit_price`).

**Notas:**
- `top_artists_revenue.sql`: sem achados. A CTE agrega vendas por `track_id` antes do join (`track` e `album` são o lado "um" por PK), então não há multiplicação. `DENSE_RANK` + `LIMIT 10` cortaria empates arbitrariamente, mas hoje as posições 1 a 11 não têm empate; `total_albums`/`total_faixas` contam só álbuns e faixas com venda.
- `unsold_tracks_audit.sql`: o anti-join `LEFT JOIN ... WHERE il.track_id IS NULL` está correto (`invoice_line.track_id` é NOT NULL); devolve 1519 faixas.
- "relatório trimestral" (`genre_revenue_breakdown.sql:2`) é cadência de publicação, não escopo de dados: não apontado.
- `track.album_id` e `track.genre_id` são nullable no banco (0 nulos hoje; o contrato exige 0 nulos), então os joins internos não perdem faixas atualmente.
