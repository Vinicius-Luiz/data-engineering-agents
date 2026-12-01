-- Ranking mensal dos 20 clientes com maior receita em 2022.
-- Fonte de dados para o dashboard de retenção da camada analytics.

WITH pagamentos AS (
    SELECT rental_id, SUM(amount) AS valor
    FROM payment
    GROUP BY rental_id
),
alugueis_2022 AS (
    SELECT
        r.customer_id,
        COUNT(r.rental_id)         AS qtd_alugueis,
        SUM(COALESCE(p.valor, 0))  AS receita
    FROM rental r
    LEFT JOIN pagamentos p ON p.rental_id = r.rental_id
    WHERE r.rental_date >= '2022-01-01'
      AND r.rental_date  < '2023-01-01'
    GROUP BY r.customer_id
)
SELECT
    c.customer_id,
    c.first_name || ' ' || c.last_name AS cliente,
    a.qtd_alugueis,
    a.receita,
    RANK() OVER (ORDER BY a.receita DESC) AS ranking
FROM customer      c
JOIN alugueis_2022 a ON a.customer_id = c.customer_id
ORDER BY ranking
LIMIT 20;
