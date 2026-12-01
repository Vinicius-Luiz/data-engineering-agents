-- Ticket médio por mês e categoria (Postgres)
WITH monthly AS (
    SELECT
        date_trunc('month', o.ordered_at) AS month,
        p.category,
        o.order_id,
        o.amount
    FROM sales.orders AS o
    JOIN sales.products AS p
        ON p.product_id = o.product_id
    WHERE o.ordered_at >= TIMESTAMP '2024-01-01'
      AND o.ordered_at <  TIMESTAMP '2025-01-01'
)
SELECT
    month,
    category,
    COUNT(order_id)            AS orders,
    ROUND(AVG(amount), 2)      AS avg_ticket
FROM monthly
GROUP BY month, category
ORDER BY month, category;
