-- Receita por cliente no último mês, incluindo clientes sem pedidos
SELECT
    c.customer_id,
    c.customer_name,
    COALESCE(SUM(o.amount), 0) AS revenue
FROM analytics.customers AS c
LEFT JOIN analytics.orders AS o
    ON o.customer_id = c.customer_id
WHERE o.order_date >= DATEADD(month, -1, CURRENT_DATE)
  AND o.status = 'completed'
GROUP BY c.customer_id, c.customer_name;
