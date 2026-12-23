-- Desempenho por vendedor, em todo o histórico: pedidos, clientes atendidos e receita líquida (sem frete).
SELECT
    e.employee_id,
    e.first_name || ' ' || e.last_name                  AS vendedor,
    COUNT(o.order_id)                                   AS total_pedidos,
    COUNT(DISTINCT o.customer_id)                       AS clientes_atendidos,
    ROUND(SUM(od.valor)::DECIMAL(12, 2), 2)             AS receita_liquida,
    ROUND(AVG(od.valor)::DECIMAL(12, 2), 2)             AS ticket_medio
FROM employees e
JOIN orders o ON o.employee_id = e.employee_id
JOIN (SELECT order_id, SUM(unit_price * quantity * (1 - discount)) AS valor
      FROM order_details
      GROUP BY order_id) od ON od.order_id = o.order_id
GROUP BY e.employee_id, e.first_name, e.last_name
ORDER BY receita_liquida DESC;
