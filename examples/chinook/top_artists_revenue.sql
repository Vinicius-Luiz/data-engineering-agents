-- Top 10 artistas por receita acumulada de vendas de faixas.
-- Fonte para o painel executivo de royalties na camada de analytics.

WITH vendas_por_faixa AS (
    SELECT track_id, SUM(unit_price * quantity) AS receita
    FROM invoice_line
    GROUP BY track_id
),
receita_por_artista AS (
    SELECT
        al.artist_id,
        SUM(v.receita) AS receita_total,
        COUNT(DISTINCT al.album_id) AS total_albums,
        COUNT(DISTINCT t.track_id)  AS total_faixas
    FROM album           al
    JOIN track            t ON t.album_id  = al.album_id
    JOIN vendas_por_faixa v ON v.track_id  = t.track_id
    GROUP BY al.artist_id
)
SELECT
    ar.name                                               AS artista,
    ra.total_albums,
    ra.total_faixas,
    ra.receita_total,
    DENSE_RANK() OVER (ORDER BY ra.receita_total DESC)    AS posicao
FROM artist            ar
JOIN receita_por_artista ra ON ra.artist_id = ar.artist_id
ORDER BY posicao
LIMIT 10;
