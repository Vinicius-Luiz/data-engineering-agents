-- Receita por subcategoria dentro de cada categoria, com ranking interno.
-- Usado na análise de portfólio para decisões de descontinuação de linhas.

WITH receita_subcategoria AS (
    SELECT
        pr.ProductSubcategoryID,
        SUM(sod.LineTotal)  AS receita,
        SUM(sod.OrderQty)   AS unidades
    FROM Production.Product     pr
    JOIN Sales.SalesOrderDetail sod ON sod.ProductID = pr.ProductID
    WHERE pr.ProductSubcategoryID IS NOT NULL
    GROUP BY pr.ProductSubcategoryID
)
SELECT
    pc.Name                                                AS categoria,
    psc.Name                                               AS subcategoria,
    rs.receita                                             AS receita_total,
    rs.unidades                                            AS unidades_vendidas,
    RANK() OVER (
        PARTITION BY pc.ProductCategoryID
        ORDER BY rs.receita DESC
    )                                                      AS ranking_na_categoria
FROM Production.ProductCategory    pc
JOIN Production.ProductSubcategory psc ON psc.ProductCategoryID    = pc.ProductCategoryID
JOIN receita_subcategoria          rs  ON rs.ProductSubcategoryID  = psc.ProductSubcategoryID
ORDER BY pc.Name, ranking_na_categoria;
