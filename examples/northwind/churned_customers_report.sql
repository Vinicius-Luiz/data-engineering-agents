-- Clientes cadastrados que nunca realizaram pedido.
-- Base para campanha de reativação do time de marketing.

SELECT customer_id, company_name, country
FROM customers
WHERE customer_id NOT IN (
    SELECT customer_id FROM orders
);
