-- Faixas do catálogo que nunca foram vendidas.
-- Auditoria periódica para limpeza de catálogo e renegociação de licenças.

SELECT t.*
FROM track         t
LEFT JOIN invoice_line il ON il.track_id = t.track_id
WHERE il.track_id IS NULL
ORDER BY t.track_id;
