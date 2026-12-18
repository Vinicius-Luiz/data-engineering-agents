-- Receita total por gênero musical, considerando faixas em playlists ativas.
-- Alimenta o relatório trimestral de licenciamento enviado às gravadoras.

SELECT
    g.name                           AS genero,
    SUM(il.unit_price * il.quantity) AS receita_total,
    COUNT(DISTINCT il.invoice_id)    AS total_faturas
FROM genre         g
JOIN track         t  ON t.genre_id    = g.genre_id
JOIN playlist_track pt ON pt.track_id = t.track_id
JOIN invoice_line  il  ON il.track_id  = t.track_id
GROUP BY g.name
ORDER BY receita_total DESC;
