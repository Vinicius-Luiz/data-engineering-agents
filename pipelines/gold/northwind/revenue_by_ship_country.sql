-- Receita líquida (sem frete), frete e pedidos por país de destino, em todo o histórico.
SELECT
    o.ship_country                                      AS pais_destino,
    COUNT(o.order_id)                                   AS total_pedidos,
    COUNT(DISTINCT o.customer_id)                       AS total_clientes,
    ROUND(SUM(od.valor)::DECIMAL(12, 2), 2)             AS receita_liquida,
    ROUND(SUM(o.freight)::DECIMAL(12, 2), 2)            AS total_frete
FROM orders o
JOIN (SELECT order_id, SUM(unit_price * quantity * (1 - discount)) AS valor
      FROM order_details
      GROUP BY order_id) od ON od.order_id = o.order_id
GROUP BY o.ship_country
ORDER BY receita_liquida DESC;
