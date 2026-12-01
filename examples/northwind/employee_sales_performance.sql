-- Performance de vendas por funcionário: pedidos fechados e receita gerada.
-- Usado no ciclo de avaliação trimestral de RH.

SELECT
    e.last_name || ', ' || e.first_name AS funcionario,
    COUNT(DISTINCT o.order_id)          AS total_pedidos,
    SUM(od.unit_price * od.quantity * (1 - od.discount)) AS receita_total
FROM employees     e
JOIN orders        o  ON o.employee_id = e.employee_id
JOIN order_details od ON od.order_id   = o.order_id
GROUP BY e.last_name, e.first_name
ORDER BY receita_total DESC;
