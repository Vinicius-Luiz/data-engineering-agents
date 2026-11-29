-- Limpeza da staging antes da carga
DELETE FROM staging.events;

UPDATE staging.customers
SET is_active = FALSE;
