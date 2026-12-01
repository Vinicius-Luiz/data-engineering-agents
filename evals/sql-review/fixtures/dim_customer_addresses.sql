-- Endereços dos clientes. Um cliente pode ter VÁRIOS endereços (entrega, cobrança, antigos).
-- Chave primária: (customer_id, address_id).
CREATE TABLE analytics.dim_customer_addresses (
    customer_id   BIGINT      NOT NULL,
    address_id    BIGINT      NOT NULL,
    address_type  VARCHAR(20) NOT NULL,
    city          VARCHAR(100),
    state         CHAR(2),
    valid_from    DATE        NOT NULL,
    valid_to      DATE,
    PRIMARY KEY (customer_id, address_id)
);
