# Perguntas respondidas: chinook

## Quanto o Rock faturou?
**Resposta: 826,65** · fonte: prata (`load_date` 2026-12-18) · contrato v0.1.0 (draft) · 2026-12-18

**Como o contrato leu a pergunta:** "faturou" → receita = `SUM(invoice_line.unit_price * quantity)` (`description.limitations`); "Rock" → `genre.name = 'Rock'`, ligado à venda por `track.genre_id` (relationships; 0 faixas sem gênero).
**Suposições:** sem período na pergunta, a receita é de todo o histórico (faturas de 2021-01-01 a 2025-12-22, segundo a descrição de `invoice_line`).

**Por que não o ouro:** `gold.genre_revenue_breakdown` tem a medida e o recorte da pergunta, mas está **reprovado**: a regra `receita_por_genero` falha nos 24 gêneros ([`check.md`](check.md#ouro)). Ela diria **2.045,34**, porque a receita junta `playlist_track` às vendas e conta cada venda uma vez por playlist ([`review.md`](review.md)). A resposta foi refeita na prata.

```sql
SELECT g.name AS genero,
       SUM(il.unit_price * il.quantity) AS receita,
       COUNT(*) AS linhas_de_venda,
       COUNT(DISTINCT il.invoice_id) AS faturas
FROM public.invoice_line il
JOIN public.track t ON t.track_id = il.track_id
JOIN public.genre g ON g.genre_id = t.genre_id
WHERE g.name = 'Rock'
GROUP BY g.name;
-- Rock · 826.65 · 835 linhas · 216 faturas
```

**Prova:** outra consulta, por subquery de `track_id` (sem join), dá 826,65; a soma da receita de todos os gêneros dá 2.328,60, igual à receita total das 2.240 linhas de venda (sem linha repetida: 2.240 ids distintos). Os mesmos números saem da origem PostgreSQL. O Rock é 35,5% da receita.
**Ressalvas:** contrato em `draft` (as definições ainda não foram assinadas). Nenhum problema conhecido toca a resposta.

## Quais os 3 artistas que mais faturaram?
**Resposta: Iron Maiden (138,60), U2 (105,93) e Metallica (90,09)** · fonte: ouro `gold.top_artists_revenue` (`load_date` 2026-12-18) · contrato v0.1.0 (draft) · 2026-12-18

**Como o contrato leu a pergunta:** "faturou" → receita = `SUM(unit_price * quantity)` (`description.limitations`), a mesma do ouro (`receita_total`: "Receita do artista"); "artista" → `artist`, ligado à venda por `album.artist_id` e `track.album_id` (0 faixas sem álbum).
**Suposições:** todo o histórico, como na pergunta anterior.

O ouro foi usado porque as 3 regras de `gold.top_artists_revenue` passam hoje, incluindo a reconciliação `receita_por_artista` com a prata ([`check.md`](check.md#ouro)).

```sql
SELECT posicao, artista, receita_total, total_albums, total_faixas
FROM gold.top_artists_revenue
WHERE posicao <= 3
ORDER BY posicao;
-- 1 · Iron Maiden · 138.60 · 21 álbuns · 123 faixas
-- 2 · U2          · 105.93 · 10 álbuns ·  91 faixas
-- 3 · Metallica   ·  90.09 · 10 álbuns ·  79 faixas
```

**Prova:** refeito na prata com uma consulta própria (`artist` → `album` → `track` → `invoice_line`, agrupado por `artist_id`): Iron Maiden 138,60, U2 105,93, Metallica 90,09, seguidos de Led Zeppelin 86,13. Igual na origem PostgreSQL.
**Ressalvas:** contrato em `draft`. Sem empate nas 3 primeiras posições.
