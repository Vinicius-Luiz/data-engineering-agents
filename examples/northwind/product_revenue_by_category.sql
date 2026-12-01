-- Top 10 produtos por receita, com categoria.
-- Alimenta o painel de mix de produtos na camada de analytics.

SELECT
    p.product_name,
    (SELECT c.category_name
       FROM categories c
      WHERE c.category_id = p.category_id) AS categoria,
    SUM(od.unit_price::numeric * od.quantity * (1 - od.discount::numeric)) AS receita_total,
    SUM(od.quantity)                                                         AS unidades_vendidas
FROM products      p
JOIN order_details od ON od.product_id = p.product_id
GROUP BY p.product_id, p.product_name
ORDER BY receita_total DESC
LIMIT 10;
