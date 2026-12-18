-- Frete total por cliente desde 1997.
-- Relatório de logística para negociar contratos com transportadoras.

SELECT
    o.order_id,
    o.order_date,
    c.company_name,
    o.freight
FROM orders o, customers c
WHERE o.order_date >= '1997-01-01';
