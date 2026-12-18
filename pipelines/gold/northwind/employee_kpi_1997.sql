-- KPIs de vendas por funcionário em 1997: receita, pedidos e ticket médio.
-- Exportado para o cubo OLAP de RH no fechamento do ano fiscal.

SELECT
    e.employee_id,
    e.last_name || ', ' || e.first_name                                           AS funcionario,
    COUNT(DISTINCT o.order_id)                                                    AS total_pedidos,
    ROUND(SUM(od.unit_price::numeric * od.quantity * (1 - od.discount::numeric)), 2) AS receita_total,
    ROUND(
        SUM(od.unit_price::numeric * od.quantity * (1 - od.discount::numeric))
        / NULLIF(COUNT(DISTINCT o.order_id), 0),
    2)                                                                            AS ticket_medio
FROM employees     e
JOIN orders        o  ON o.employee_id = e.employee_id
JOIN order_details od ON od.order_id   = o.order_id
WHERE o.order_date >= '1997-01-01'
  AND o.order_date  < '1998-01-01'
GROUP BY e.employee_id, e.last_name, e.first_name
ORDER BY receita_total DESC;
