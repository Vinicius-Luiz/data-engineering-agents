-- Receita total e quantidade de itens por dia
SELECT
    o.order_date,
    SUM(o.order_total)   AS revenue,
    COUNT(oi.item_id)    AS items_sold
FROM analytics.orders AS o
JOIN analytics.order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY o.order_date
ORDER BY o.order_date;
