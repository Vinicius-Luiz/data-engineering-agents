-- Receita por cliente no ano de 2022.
-- Usado pelo time de CRM para identificar os clientes de maior valor
-- e acionar campanhas de fidelização.

SELECT
    c.first_name || ' ' || c.last_name AS cliente,
    COUNT(r.rental_id)                 AS total_alugueis,
    SUM(p.amount)                      AS receita_total
FROM customer c
JOIN rental  r ON r.customer_id = c.customer_id
JOIN payment p ON p.rental_id   = r.rental_id
WHERE EXTRACT(YEAR FROM r.rental_date) = 2022
GROUP BY c.first_name, c.last_name
ORDER BY receita_total DESC;
