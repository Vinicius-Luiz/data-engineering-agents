-- KPIs anuais de vendedores em 2023: receita, pedidos, ticket médio e ranking.
-- Fonte para o dashboard executivo de Sales Performance na camada gold.

WITH vendas_2023 AS (
    SELECT
        soh.SalesPersonID,
        COUNT(soh.SalesOrderID) AS total_pedidos,
        SUM(soh.TotalDue)       AS receita_total
    FROM Sales.SalesOrderHeader soh
    WHERE soh.OrderDate >= '2023-01-01'
      AND soh.OrderDate  < '2024-01-01'
      AND soh.SalesPersonID IS NOT NULL
    GROUP BY soh.SalesPersonID
)
SELECT
    p.BusinessEntityID                                          AS vendedor_id,
    p.FirstName || ' ' || p.LastName                            AS vendedor,
    st.Name                                                     AS territorio,
    v.total_pedidos,
    ROUND(v.receita_total, 2)                                   AS receita_total,
    ROUND(v.receita_total / NULLIF(v.total_pedidos, 0), 2)     AS ticket_medio,
    RANK() OVER (ORDER BY v.receita_total DESC)                 AS ranking
FROM vendas_2023           v
JOIN Sales.SalesPerson     sp ON sp.BusinessEntityID = v.SalesPersonID
JOIN Person.Person          p ON p.BusinessEntityID  = sp.BusinessEntityID
LEFT JOIN Sales.SalesTerritory st ON st.TerritoryID  = sp.TerritoryID
ORDER BY ranking;

-- Dialeto: traduzida de T-SQL para DuckDB só na sintaxe (+ → || na concatenação; datas '20230101' → '2023-01-01'); a lógica, com seus erros, é a original.
