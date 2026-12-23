SELECT
    c.company_name                                                       AS cliente,
    c.country                                                            AS pais,
    COUNT(o.order_id)                                                    AS total_pedidos,
    ROUND(SUM(od.valor)::DECIMAL(12, 2), 2) AS total_produtos,
    ROUND(SUM(o.freight)::DECIMAL(12, 2), 2)                             AS total_frete,
    ROUND(SUM(od.valor + o.freight)::DECIMAL(12, 2), 2) AS total_gasto
FROM customers c
JOIN orders o         ON o.customer_id = c.customer_id
JOIN (SELECT order_id, SUM(unit_price * quantity * (1 - discount)) AS valor   -- um por pedido: o frete não se repete
      FROM order_details
      GROUP BY order_id) od ON od.order_id = o.order_id
GROUP BY c.company_name, c.country
ORDER BY total_gasto DESC;
