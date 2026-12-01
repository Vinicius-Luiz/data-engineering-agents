-- Receita por estado
SELECT
    a.state,
    SUM(o.amount) AS revenue
FROM analytics.orders AS o
JOIN analytics.dim_customer_addresses AS a
    ON a.customer_id = o.customer_id
GROUP BY a.state;
