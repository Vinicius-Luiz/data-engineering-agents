-- Pedidos por vendedor desde 2023 com receita total.
-- Relatório semanal de acompanhamento de metas da área comercial.

SELECT
    soh.SalesOrderID,
    soh.OrderDate,
    p.FirstName || ' ' || p.LastName AS vendedor,
    soh.TotalDue
FROM Sales.SalesOrderHeader soh,
     Person.Person           p,
     Sales.SalesPerson       sp
WHERE soh.OrderDate >= '2023-01-01';

-- Dialeto: traduzida de T-SQL para DuckDB só na sintaxe (+ → || na concatenação); a lógica, com seus erros, é a original.
