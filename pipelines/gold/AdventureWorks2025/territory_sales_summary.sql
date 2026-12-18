-- Resumo de vendas por território: pedidos, receita e custo operacional.
-- Base para o relatório regional trimestral enviado ao CFO.

SELECT
    st.Name                        AS territorio,
    st."Group"                     AS regiao,
    COUNT(soh.SalesOrderID)        AS total_pedidos,
    SUM(soh.TotalDue)              AS receita_total,
    SUM(soh.Freight)               AS frete_total
FROM Sales.SalesTerritory   st
JOIN Sales.SalesOrderHeader soh ON soh.TerritoryID = st.TerritoryID
GROUP BY st.TerritoryID, st.Name, st."Group"
ORDER BY receita_total DESC;

-- Dialeto: traduzida de T-SQL para DuckDB só na sintaxe ([Group] → "Group"); a lógica, com seus erros, é a original.
