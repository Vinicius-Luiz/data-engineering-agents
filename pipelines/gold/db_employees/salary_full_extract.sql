-- Extração completa da tabela de salários para carga no data warehouse.
-- Job agendado que roda toda noite no pipeline de ingestão.

SELECT *
FROM employees.salary;
