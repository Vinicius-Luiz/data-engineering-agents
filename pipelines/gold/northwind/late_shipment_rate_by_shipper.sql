SELECT
    s.shipper_id,
    s.company_name                                                 AS transportadora,
    COUNT(*)                                                       AS pedidos_enviados,
    COUNT(*) FILTER (WHERE o.shipped_date > o.required_date)       AS pedidos_atrasados,
    ROUND(100.0 * COUNT(*) FILTER (WHERE o.shipped_date > o.required_date) / COUNT(*), 2) AS pct_atraso,
    ROUND(AVG(date_diff('day', o.order_date, o.shipped_date)), 1)  AS media_dias_ate_envio
FROM orders o
JOIN shippers s ON s.shipper_id = o.ship_via
WHERE o.shipped_date IS NOT NULL
GROUP BY s.shipper_id, s.company_name
ORDER BY pct_atraso DESC;
