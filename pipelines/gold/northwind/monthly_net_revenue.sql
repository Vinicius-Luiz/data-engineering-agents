SELECT
    date_trunc('month', o.order_date)::DATE AS mes,
    COUNT(DISTINCT o.order_id)              AS total_pedidos,
    COUNT(DISTINCT o.customer_id)           AS clientes_ativos,
    ROUND(SUM(od.unit_price::DECIMAL(10, 2) * od.quantity * (1 - od.discount::DECIMAL(4, 2))), 2) AS receita_liquida
FROM orders o
JOIN order_details od ON od.order_id = o.order_id
GROUP BY mes
ORDER BY mes;
