-- Filmes com desempenho acima da média de aluguéis.
-- Alimenta o relatório semanal de catálogo para decisão de reposição de estoque.

SELECT
    f.title,
    COUNT(r.rental_id) AS total_alugueis
FROM film f
JOIN inventory i ON i.film_id      = f.film_id
JOIN rental    r ON r.inventory_id = i.inventory_id
GROUP BY f.title
HAVING COUNT(r.rental_id) > (
    SELECT AVG(cnt)
    FROM (
        SELECT COUNT(r2.rental_id) AS cnt
        FROM film f2
        JOIN inventory i2 ON i2.film_id      = f2.film_id
        JOIN rental    r2 ON r2.inventory_id = i2.inventory_id
        GROUP BY f2.film_id
    ) sub
)
ORDER BY total_alugueis DESC;
