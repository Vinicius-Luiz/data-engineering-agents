-- Evolução anual do salário médio, mediana e amplitude entre 2000 e 2009.
-- Série histórica para o modelo de projeção salarial da área financeira.

SELECT
    EXTRACT(YEAR FROM from_date)::int                                 AS ano,
    COUNT(DISTINCT employee_id)                                       AS funcionarios_com_reajuste,
    ROUND(AVG(amount), 2)                                             AS salario_medio,
    ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY amount), 2)    AS mediana,
    MIN(amount)                                                       AS salario_minimo,
    MAX(amount)                                                       AS salario_maximo
FROM employees.salary
WHERE from_date >= '2000-01-01'
  AND from_date  < '2010-01-01'
GROUP BY EXTRACT(YEAR FROM from_date)
ORDER BY ano;
