## SQL Review: pipelines/gold/AdventureWorks2025/*.sql (tsql)
5 arquivo(s) · 🔴 3 erro(s) · 🟡 1 aviso(s) · 🔵 2 info · schema: consultado em AdventureWorks2025 (SQL Server 17, 2026-12-03) · contrato: `AdventureWorks2025-vendas-produtos` v0.1.0 (`draft`, ainda não aprovado)
> Revisão feita no dialeto da origem (T-SQL), antes de a query virar receita do ouro. A receita em `pipelines/gold/` só traduziu a sintaxe para o DuckDB (nota no fim de cada `.sql`), então os achados de lógica valem nela.

As 5 queries compilam (plano estimado com `SET SHOWPLAN_TEXT ON`). `product_hierarchy_revenue.sql` está correta: agrega `LineTotal` (receita do item) por subcategoria antes do join, e os joins são pela PK de `ProductSubcategory` e `ProductCategory`, sem duplicação.

### 🔵 `product_revenue_by_category.sql:1` · correctness
O cabeçalho promete "Top 10 produtos por receita, com categoria e subcategoria", mas o `SELECT` (linhas 5-11) só devolve `categoria`: o painel de mix de produtos fica sem a subcategoria. Receita (`SUM(LineTotal)`) e joins estão corretos; todo produto vendido tem subcategoria (regra `produto_vendido_tem_subcategoria` do contrato: 0 violações), então `categoria` nunca sai NULL hoje.
**Sugestão:** troque a subquery correlacionada por joins e exponha a subcategoria:
```sql
SELECT TOP 10 pr.Name AS produto, pc.Name AS categoria, psc.Name AS subcategoria,
       SUM(sod.LineTotal) AS receita_total, SUM(sod.OrderQty) AS unidades_vendidas
FROM Production.Product pr
JOIN Sales.SalesOrderDetail sod ON sod.ProductID = pr.ProductID
LEFT JOIN Production.ProductSubcategory psc ON psc.ProductSubcategoryID = pr.ProductSubcategoryID
LEFT JOIN Production.ProductCategory pc ON pc.ProductCategoryID = psc.ProductCategoryID
GROUP BY pr.ProductID, pr.Name, pc.Name, psc.Name
ORDER BY receita_total DESC;
```

### 🔴 `salesperson_annual_kpi.sql:8` · correctness
`receita_total` soma `TotalDue`, que o contrato (draft) e a coluna calculada definem como `SubTotal + TaxAmt + Freight`: inclui imposto e frete, não é receita. Em 2023, para pedidos com vendedor, `SUM(TotalDue)` = 28.473.635,04 contra `SUM(SubTotal)` = 25.232.912,45: o dashboard executivo superestima a receita em 3.240.722,59 (+12,8%), e o `ticket_medio` e o `ranking` herdam o erro.
**Sugestão:** `SUM(soh.SubTotal) AS receita_total` (ou `SUM(sod.LineTotal)` a partir dos itens; o contrato garante `SubTotal = SUM(LineTotal)` com 0 violações).

### 🔵 `salesperson_annual_kpi.sql:26` · correctness
`territorio` vem de `SalesPerson.TerritoryID`, que é o território **atual** do vendedor (descrição do banco e do contrato), não o dos pedidos de 2023. Em 2023, 384 de 1.093 pedidos com vendedor (8 de 14 vendedores) foram feitos em território diferente do atual. O `LEFT JOIN` está certo (3 vendedores não têm território).
**Sugestão:** se o KPI deve refletir onde as vendas de 2023 ocorreram, derive o território de `soh.TerritoryID` (ex.: o território com maior receita do vendedor no ano); senão, renomeie a coluna para `territorio_atual`.

### 🔴 `salesperson_orders_report.sql:10` · SR002
Produto cartesiano: `p`, `sp` não têm condição de ligação com o resto da consulta (nem ON, nem predicado no WHERE).
**Evidência:** 29.773 pedidos desde 2023 × 19.972 pessoas × 17 vendedores ≈ 10,1 bilhões de linhas, em vez das 3.321 linhas esperadas (pedidos com vendedor desde 2023). `SalesOrderHeader.SalesPersonID` → `SalesPerson.BusinessEntityID` é FK declarada, e `SalesPerson.BusinessEntityID` existe em `Person.Person` (cadeia de FKs via `HumanResources.Employee`).
**Sugestão:**
```sql
FROM Sales.SalesOrderHeader soh
JOIN Sales.SalesPerson sp ON sp.BusinessEntityID = soh.SalesPersonID
JOIN Person.Person     p  ON p.BusinessEntityID  = sp.BusinessEntityID
WHERE soh.OrderDate >= '20230101'
```
O `JOIN` com `SalesPerson` também descarta os pedidos online (88% da tabela, `SalesPersonID` NULL), que não pertencem a nenhum vendedor.

### 🟡 `salesperson_orders_report.sql:8` · correctness
O cabeçalho diz "com receita total", mas a coluna é `TotalDue`, que o contrato (draft) define como `SubTotal + TaxAmt + Freight` (inclui imposto e frete). Nos 3.321 pedidos com vendedor desde 2023, `TotalDue` soma 78.748.043,17 contra 69.808.363,25 de `SubTotal` (+12,8%); quem acompanha metas somando esta coluna mede a meta errada.
**Sugestão:** `soh.SubTotal AS receita` (mantenha `TotalDue` só se o relatório for de valor faturado ao cliente, e nomeie assim).

### 🔴 `territory_sales_summary.sql:8` · correctness
`receita_total` soma `TotalDue`, que inclui imposto e frete (contrato draft; coluna calculada `SubTotal + TaxAmt + Freight`). Sobre toda a tabela, `SUM(TotalDue)` = 123.216.786,12 contra `SUM(SubTotal)` = 109.846.381,40: o relatório ao CFO superestima a receita em 13.370.404,72 (+12,2%), e o frete aparece duas vezes (dentro de `receita_total` e em `frete_total`).
**Sugestão:** `SUM(soh.SubTotal) AS receita_total`; se quiser o total faturado, exponha `SUM(soh.TotalDue) AS total_faturado` separado.

**Notas:**
- Regras determinísticas (`tools/sql_rules.py --dialect tsql`): só SR002; nenhuma nota de trecho não lido.
- `territory_sales_summary.sql` não tem filtro de data (soma 2022-05-30 a 2025-06-29). O cabeçalho fala em "relatório regional trimestral enviado ao CFO", o que parece cadência de publicação e não escopo do dado; por isso não virou achado. Se o relatório deve cobrir só o trimestre, falta o filtro em `OrderDate`.
- `territory_sales_summary.sql` chama `Freight` de "custo operacional"; `Freight` é frete cobrado do cliente, e o custo do território está em `SalesTerritory.CostYTD`/`CostLastYear`. Não apontado: a intenção não está clara.
- `product_revenue_by_category.sql`: a subquery correlacionada roda sobre 504 produtos e tabelas pequenas; não vale achado de performance.
- Os dados terminam em 2025-06-29: qualquer relatório "desde 2023" ou "semanal" hoje devolve dados de 17 meses atrás.
