-- Pedidos de um dia específico com e-mail corporativo
SELECT order_id, customer_email, amount
FROM analytics.fct_orders
WHERE DATE(created_at) = '2024-03-15'
  AND customer_email LIKE '%@empresa.com.br';
