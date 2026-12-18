-- Top 10 produtos por receita, com categoria e subcategoria.
-- Publicado no painel de mix de produtos da diretoria de operações.

SELECT
    pr.Name                                                                       AS produto,
    (SELECT pc.Name
       FROM Production.ProductSubcategory psc
       JOIN Production.ProductCategory    pc ON pc.ProductCategoryID = psc.ProductCategoryID
      WHERE psc.ProductSubcategoryID = pr.ProductSubcategoryID)                  AS categoria,
    SUM(sod.LineTotal)                                                            AS receita_total,
    SUM(sod.OrderQty)                                                             AS unidades_vendidas
FROM Production.Product          pr
JOIN Sales.SalesOrderDetail      sod ON sod.ProductID = pr.ProductID
GROUP BY pr.ProductID, pr.Name, pr.ProductSubcategoryID
ORDER BY receita_total DESC
LIMIT 10;

-- Dialeto: traduzida de T-SQL para DuckDB só na sintaxe (TOP 10 → LIMIT 10); a lógica, com seus erros, é a original.
