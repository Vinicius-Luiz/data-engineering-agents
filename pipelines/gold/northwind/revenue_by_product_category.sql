SELECT
    cat.category_name                                        AS categoria,
    COUNT(DISTINCT p.product_id)                             AS produtos_vendidos,
    SUM(od.quantity)                                         AS unidades_vendidas,
    ROUND(SUM(od.unit_price * od.quantity * (1 - od.discount))::DECIMAL(12, 2), 2) AS receita
FROM categories cat
JOIN products p       ON p.category_id = cat.category_id
JOIN order_details od ON od.product_id = p.product_id
WHERE p.discontinued = 0
GROUP BY cat.category_name
ORDER BY receita DESC;
