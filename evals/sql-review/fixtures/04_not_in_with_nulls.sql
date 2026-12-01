-- Clientes que nunca abriram chamado
SELECT c.customer_id, c.email
FROM crm.customers AS c
WHERE c.customer_id NOT IN (
    SELECT t.customer_id
    FROM support.tickets AS t
);
