-- Estatísticas de filmografia por ator: total de filmes, aluguéis gerados
-- e posição no ranking geral. Usado na página pública de atores do site.

WITH contagem AS (
    SELECT
        a.actor_id,
        a.first_name || ' ' || a.last_name AS ator,
        COUNT(DISTINCT f.film_id)           AS total_filmes,
        COUNT(r.rental_id)                  AS total_alugueis
    FROM actor      a
    JOIN film_actor fa ON fa.actor_id    = a.actor_id
    JOIN film        f ON f.film_id      = fa.film_id
    JOIN inventory   i ON i.film_id      = f.film_id
    JOIN rental      r ON r.inventory_id = i.inventory_id
    WHERE r.return_date IS NOT NULL
    GROUP BY a.actor_id, a.first_name, a.last_name
)
SELECT
    ator,
    total_filmes,
    total_alugueis,
    DENSE_RANK() OVER (ORDER BY total_alugueis DESC) AS posicao_ranking
FROM contagem
ORDER BY posicao_ranking
LIMIT 20;
