-- Headcount e salário médio atual por departamento.
-- Publicado mensalmente no dashboard de People Analytics.

SELECT
    d.dept_name                      AS departamento,
    COUNT(DISTINCT e.id)             AS total_funcionarios,
    ROUND(AVG(s.amount), 2)          AS salario_medio
FROM employees.department          d
JOIN employees.department_employee de ON de.department_id = d.id
JOIN employees.employee             e ON e.id              = de.employee_id
JOIN employees.salary               s ON s.employee_id     = e.id
                                     AND s.to_date = '9999-01-01'
GROUP BY d.id, d.dept_name
ORDER BY salario_medio DESC;
