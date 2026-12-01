-- Artistas do catálogo que ainda não geraram nenhuma receita de vendas.
-- Usado pelo time editorial para decidir remoção ou promoção de catálogo.

SELECT ar.artist_id, ar.name AS artista
FROM artist ar
WHERE ar.artist_id NOT IN (
    SELECT al.artist_id
    FROM album       al
    JOIN track        t  ON t.album_id  = al.album_id
    JOIN invoice_line il ON il.track_id = t.track_id
);
