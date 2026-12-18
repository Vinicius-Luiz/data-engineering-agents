-- Headcount de engenheiros ativos por data de início no cargo.
-- Relatório de workforce planning enviado à diretoria de tecnologia.

SELECT
    e.id,
    e.first_name || ' ' || e.last_name AS funcionario,
    t.title,
    t.from_date                         AS cargo_desde
FROM employees.employee e
JOIN employees.title    t ON t.employee_id = e.id
WHERE t.title LIKE '%Engineer%'
ORDER BY t.from_date DESC
LIMIT 100;
