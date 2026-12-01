-- Benchmark salarial por departamento: média, mediana, min e max do salário vigente.
-- Usado no processo anual de bandas salariais pelo time de Compensation & Benefits.

WITH membros_atuais AS (
    SELECT employee_id, department_id
    FROM employees.department_employee
    WHERE to_date = '9999-01-01'
),
salarios_atuais AS (
    SELECT employee_id, amount
    FROM employees.salary
    WHERE to_date = '9999-01-01'
)
SELECT
    d.dept_name                                                       AS departamento,
    COUNT(DISTINCT ma.employee_id)                                    AS total_funcionarios,
    ROUND(AVG(sa.amount), 2)                                          AS salario_medio,
    ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY sa.amount), 2) AS mediana,
    MIN(sa.amount)                                                    AS salario_minimo,
    MAX(sa.amount)                                                    AS salario_maximo
FROM employees.department  d
JOIN membros_atuais        ma ON ma.department_id = d.id
JOIN salarios_atuais       sa ON sa.employee_id   = ma.employee_id
GROUP BY d.id, d.dept_name
ORDER BY salario_medio DESC;
