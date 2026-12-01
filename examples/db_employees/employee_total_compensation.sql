-- Compensação total paga a cada funcionário ao longo da carreira.
-- Relatório de RH para auditoria de folha de pagamento histórica.

SELECT
    e.id,
    e.first_name || ' ' || e.last_name AS funcionario,
    e.hire_date,
    SUM(s.amount)                       AS compensacao_total
FROM employees.employee e
JOIN employees.salary   s ON s.employee_id = e.id
GROUP BY e.id, e.first_name, e.last_name, e.hire_date
ORDER BY compensacao_total DESC
LIMIT 20;
