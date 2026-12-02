# SQL Review: examples/ · 2026-12-02

26 arquivos em 6 bancos · 🔴 11 · 🟡 13 · 🔵 8

| banco | engine (dialeto) | arquivos | 🔴 | 🟡 | 🔵 | sem achados |
|---|---|---|---|---|---|---|
| AdventureWorks2025 | SQL Server (tsql) | 5 | 3 | 2 | 1 | product_hierarchy_revenue.sql |
| StackOverflow2010 | SQL Server (tsql) | 2 | 2 | 2 | 2 | - |
| chinook | PostgreSQL (postgres) | 4 | 1 | 2 | 1 | top_artists_revenue.sql |
| db_employees | PostgreSQL (postgres) | 6 | 4 | 2 | 1 | - |
| northwind | PostgreSQL (postgres) | 5 | 1 | 3 | 1 | employee_kpi_1997.sql, product_revenue_by_category.sql |
| pagila | PostgreSQL (postgres) | 4 | 0 | 2 | 2 | film_rental_benchmark.sql |

**Os mais graves**
- `AdventureWorks2025/salesperson_orders_report.sql` e `northwind/freight_cost_by_customer.sql`: produto cartesiano (≈ 10,1 bilhões de linhas e 61.698 linhas, respectivamente).
- `db_employees/department_salary_benchmark.sql` e `salary_trend_2000_2009.sql`: **não compilam** (`round(double precision, integer)` não existe).
- `chinook/genre_revenue_breakdown.sql`: receita inflada 2,46x pelo join com `playlist_track`.
- `AdventureWorks2025` (KPI de vendedores e resumo por território): `TotalDue` usado como receita, +12,8% e +12,2% sobre a receita de vendas.
- `StackOverflow2010/top_users_2009.sql`: o `LEFT JOIN` vira `INNER` e o join com `Comments` multiplica `Score`.
- `db_employees/department_headcount_salary.sql`: headcount sem filtro de vigência, 229.450 em vez de 207.114.

Como foi feito: regras determinísticas (`tools/sql_rules.py`), compilação de cada query pelo plano estimado nos bancos de origem (nada foi executado), schema real (notas em `.agent-notes/`) e o contrato ODCS de cada pasta. **Todos os contratos estão em `status: draft`**: são evidência, mas ainda não foram aprovados por um humano. Os números de evidência vêm de consultas read-only feitas em 2026-12-02.

---

## AdventureWorks2025 (tsql) · schema: consultado · contrato: `adventureworks2025-vendas` (draft)

### 🔵 `product_revenue_by_category.sql:1` · correctness
O cabeçalho promete "Top 10 produtos por receita, com categoria e subcategoria", mas o `SELECT` (linhas 5-11) devolve só a categoria. O painel da diretoria fica sem a subcategoria.
**Sugestão:** acrescente a subcategoria e troque a subquery escalar por joins (o `LEFT JOIN` preserva produtos sem subcategoria; hoje nenhum deles foi vendido, segundo o contrato):
```sql
SELECT TOP 10 pr.Name AS produto, pc.Name AS categoria, psc.Name AS subcategoria,
       SUM(sod.LineTotal) AS receita_total, SUM(sod.OrderQty) AS unidades_vendidas
FROM Production.Product pr
JOIN Sales.SalesOrderDetail sod ON sod.ProductID = pr.ProductID
LEFT JOIN Production.ProductSubcategory psc ON psc.ProductSubcategoryID = pr.ProductSubcategoryID
LEFT JOIN Production.ProductCategory    pc  ON pc.ProductCategoryID     = psc.ProductCategoryID
GROUP BY pr.ProductID, pr.Name, pc.Name, psc.Name
ORDER BY receita_total DESC;
```

### 🔴 `salesperson_annual_kpi.sql:8` · correctness
`receita_total` soma `TotalDue`, que o contrato define como "SubTotal + TaxAmt + Freight. NÃO é receita de vendas" (coluna calculada `isnull((SubTotal+TaxAmt)+Freight, 0)` no banco). Em 2023, para pedidos com vendedor, `SUM(TotalDue)` = 28.473.635,04 contra `SUM(SubTotal)` = 25.232.912,45: a receita e o ticket médio (linha 21) do dashboard executivo saem **12,8% acima**. O ranking pode mudar, porque imposto e frete variam por território.
**Sugestão:** `SUM(soh.SubTotal) AS receita_total` na linha 8.

### 🔴 `salesperson_orders_report.sql:10` · SR002
Join sem condição ligando `p`, `sp` (nem ON, nem predicado no WHERE): produto cartesiano.
**Evidência:** `SalesOrderHeader`, `Person` e `SalesPerson` estão separadas por vírgula, sem nenhum predicado de ligação. São 29.773 pedidos desde 2023 × 19.972 pessoas × 17 vendedores ≈ **10,1 bilhões de linhas**, em vez dos 3.321 pedidos com vendedor. O plano compila, então o relatório semanal roda até estourar.
**Sugestão:**
```sql
SELECT soh.SalesOrderID, soh.OrderDate, p.FirstName + ' ' + p.LastName AS vendedor, soh.SubTotal AS receita
FROM Sales.SalesOrderHeader soh
JOIN Sales.SalesPerson sp ON sp.BusinessEntityID = soh.SalesPersonID
JOIN Person.Person     p  ON p.BusinessEntityID  = sp.BusinessEntityID
WHERE soh.OrderDate >= '20230101';
```

### 🟡 `salesperson_orders_report.sql:8` · correctness
O cabeçalho (linha 1) chama de "receita total" a coluna `TotalDue`, que inclui imposto e frete (contrato: "TotalDue INCLUI imposto e frete"). Quem somar essa coluna para acompanhar metas superestima a receita em cerca de 12%.
**Sugestão:** use `soh.SubTotal` (já incluído no SQL sugerido acima).

### 🔴 `territory_sales_summary.sql:8` · correctness
`receita_total` soma `TotalDue` (imposto + frete inclusos, segundo o contrato). No período todo, 123.216.786,12 contra 109.846.381,40 de `SubTotal`: **12,2% a mais**. Além disso, o frete (3.183.430,25) entra duas vezes no relatório: dentro de `receita_total` e de novo em `frete_total` (linha 9).
**Sugestão:** `SUM(soh.SubTotal) AS receita_total`.

### 🟡 `territory_sales_summary.sql:2` · correctness
O cabeçalho diz "Base para o relatório regional **trimestral**", mas não há filtro de data: a query soma todo o histórico (2022-05-30 a 2025-06-29). O CFO recebe 3 anos como se fossem um trimestre. (O cabeçalho também chama o frete de "custo operacional": `Freight` é o frete cobrado no pedido; o custo do território está em `SalesTerritory.CostYTD`.)
**Sugestão:** parametrize o trimestre: `WHERE soh.OrderDate >= @inicio_trimestre AND soh.OrderDate < DATEADD(QUARTER, 1, @inicio_trimestre)`.

---

## StackOverflow2010 (tsql) · schema: consultado · contrato: `stackoverflow2010-qa` (draft)

### 🔴 `top_users_2009.sql:14` · correctness
`WHERE YEAR(p.CreationDate) = 2009` filtra a tabela da direita do `LEFT JOIN` (linha 10): usuários sem post têm `p.CreationDate` NULL e são descartados. O `LEFT JOIN` vira `INNER`, contrariando o cabeçalho (linha 2: "Usuários sem nenhum post também devem aparecer").
**Sugestão:** mova o filtro para o `ON`: `LEFT JOIN dbo.Posts p ON p.OwnerUserId = u.Id AND p.CreationDate >= '20090101' AND p.CreationDate < '20100101'` (veja também o achado de cardinalidade abaixo).

### 🔴 `top_users_2009.sql:12` · cardinality
O `LEFT JOIN dbo.Comments` multiplica cada post pelo número de comentários dele. `Comments.PostId` não é único: não há índice nem constraint, e o contrato diz "Um post tem N comentários". Então `SUM(p.Score)` (linha 6) soma o score do post uma vez por comentário, e `COUNT(p.Id)` (linha 8) conta posts repetidos. `total_score` e `avg_score` saem errados, e o ranking é ordenado por `total_score`.
**Sugestão:** agregue os comentários por post antes do join, como em `top_users_2009_fixed.sql` (CTE `comment_counts`).

### 🟡 `top_users_2009.sql:8` · correctness
`SUM(p.Score) / COUNT(p.Id)` é `int / int`: o T-SQL trunca a média (ex.: 7/2 = 3). Depois de corrigir o `LEFT JOIN`, usuários sem post dão `COUNT = 0` e erro de divisão por zero.
**Sugestão:** `CAST(SUM(p.Score) AS DECIMAL(18,2)) / NULLIF(COUNT(p.Id), 0)`.

### 🟡 `top_users_2009.sql:15` · correctness
`GROUP BY u.DisplayName, u.Reputation` agrupa pessoas diferentes que têm o mesmo nome e a mesma reputação. O contrato diz "DisplayName NÃO é único; agrupe por Id". No banco, 8.535 pares (DisplayName, Reputation) se repetem e juntam **35.109 usuários**.
**Sugestão:** `GROUP BY u.Id, u.DisplayName, u.Reputation` e devolva `u.Id`.

### 🔵 `top_users_2009.sql:14` · SR005
Função aplicada à coluna no filtro (`YEAR(p.CreationDate)`): impede uso de índice/partição.
**Evidência:** hoje `Posts` não tem índice em `CreationDate`, então o ganho imediato é nulo. O plano estimado já varre `Posts` inteira (3,7 milhões de linhas, 6,7 GB).
**Sugestão:** `p.CreationDate >= '20090101' AND p.CreationDate < '20100101'`.

### 🔵 `top_users_2009_fixed.sql:16` · performance
A versão corrigida está certa nos resultados, mas o plano estimado faz `Clustered Index Scan` em `Posts` (6,7 GB, EstimateIO 591) e em `Comments` (1,3 GB, EstimateIO 125): o banco não tem índice secundário nenhum. A CTE `comment_counts` também conta os comentários de **todos** os 3,7 milhões de posts, não só os de 2009. Cada execução lê cerca de 8 GB.
**Sugestão:** se a query for recorrente, avalie com `sql-suggest-fix` (o humano cria): `CREATE INDEX IX_Posts_CreationDate ON dbo.Posts (CreationDate) INCLUDE (OwnerUserId, Score)` e `CREATE INDEX IX_Comments_PostId ON dbo.Comments (PostId)`.

---

## chinook (postgres) · schema: consultado · contrato: `chinook-catalogo-vendas` (draft)

### 🔵 `artists_catalog_coverage.sql:6` · SR006
NOT IN com subquery: um único NULL na subquery faz a query retornar zero linhas, sem erro.
**Evidência:** severidade rebaixada de `warning` para `info`. A coluna da subquery, `album.artist_id`, é `NOT NULL` no banco, e os `JOIN`s são internos, então hoje o risco não existe. `NOT EXISTS` continua sendo a forma mais robusta.
**Sugestão:** `WHERE NOT EXISTS (SELECT 1 FROM album al JOIN track t ON t.album_id = al.album_id JOIN invoice_line il ON il.track_id = t.track_id WHERE al.artist_id = ar.artist_id)`.

### 🔴 `genre_revenue_breakdown.sql:10` · cardinality
O `JOIN playlist_track` multiplica cada venda pelo número de playlists da faixa. A PK de `playlist_track` é `(playlist_id, track_id)`, e o contrato diz: "toda faixa está em 2 ou mais playlists: juntá-la com vendas multiplica a receita". Receita total com o join: **5.738,28**. Receita real: **2.328,60** (2,46x). Rock sai 2.045,34 em vez de 826,65. O filtro de "playlists ativas" do cabeçalho não pode ser a justificativa: o contrato diz "Não existe conceito de playlist 'ativa' no modelo".
**Sugestão:** remova o join com `playlist_track` (linha 10). Se a regra de negócio exigir "faixa em alguma playlist", use `WHERE EXISTS (SELECT 1 FROM playlist_track pt WHERE pt.track_id = t.track_id)`.

### 🟡 `genre_revenue_breakdown.sql:2` · correctness
O cabeçalho diz "relatório **trimestral** de licenciamento", mas não há filtro de período: soma todas as vendas (faturas de 2021-01-01 a 2025-12-22). `invoice_line` não tem data, então o filtro precisa de `invoice`.
**Sugestão:** `JOIN invoice i ON i.invoice_id = il.invoice_id WHERE i.invoice_date >= :inicio_trimestre AND i.invoice_date < :inicio_trimestre + INTERVAL '3 months'`.

### 🟡 `unsold_tracks_audit.sql:4` · SR001
SELECT * traz todas as colunas: quebra quando a origem muda e, em bancos colunares, lê colunas que ninguém usa.
**Sugestão:** liste as colunas da auditoria (ex.: `t.track_id, t.name, t.album_id, t.genre_id, t.unit_price`). O anti-join em si está correto.

---

## db_employees (postgres) · schema: consultado · contrato: `db_employees-rh` (draft)

### 🟡 `active_engineers_headcount.sql:11` · correctness
O cabeçalho promete "Headcount de engenheiros **ativos**", mas a query não filtra vigência (`t.to_date = '9999-01-01'`, que o contrato exige para "ativos") e não conta nada: lista 100 linhas (`LIMIT 100`). Existem 120.510 engenheiros ativos, e 107.371 das 227.881 linhas `'%Engineer%'` são cargos antigos. Hoje as 100 linhas mais recentes são todas vigentes, por acaso da ordenação. A diretoria recebe uma lista truncada, não um headcount.
**Sugestão:**
```sql
SELECT t.title, date_trunc('year', t.from_date)::date AS ano_inicio_cargo, COUNT(*) AS headcount
FROM employees.title t
WHERE t.title LIKE '%Engineer%' AND t.to_date = '9999-01-01'
GROUP BY 1, 2 ORDER BY 2 DESC, 1;
```

### 🔵 `active_engineers_headcount.sql:11` · SR007
LIKE com curinga no início (`'%Engineer%'`): varre a tabela toda.
**Evidência:** `title` tem 44 MB e não tem índice em `title` fora da PK, então o custo é baixo. Se os cargos forem só `Engineer`, `Senior Engineer` e `Assistant Engineer`, `t.title IN (...)` é mais explícito.

### 🔴 `department_headcount_salary.sql:9` · correctness
O join com `department_employee` não filtra vigência (`de.to_date = '9999-01-01'`). O contrato diz que toda pergunta sobre "atual" precisa "desse filtro em CADA tabela temporal do join". Quem mudou de departamento conta em todos por onde passou, com o salário atual. Headcount total: **229.450 em vez de 207.114** (+22.336; Development 68.392 em vez de 61.386). O salário médio também mistura ex-membros. O join com `employee` (linha 10) não é necessário.
**Sugestão:** `JOIN employees.department_employee de ON de.department_id = d.id AND de.to_date = '9999-01-01'` e `JOIN employees.salary s ON s.employee_id = de.employee_id AND s.to_date = '9999-01-01'`.

### 🔴 `department_salary_benchmark.sql:18` · correctness
**Não compila:** "não existe a função round(double precision, integer)". `PERCENTILE_CONT` devolve `double precision`, e o PostgreSQL só tem `ROUND(numeric, int)`. O resto da query está correto: filtra vigência nas duas tabelas temporais.
**Sugestão:** `ROUND((PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY sa.amount))::numeric, 2) AS mediana`.

### 🔴 `employee_total_compensation.sql:8` · correctness
`SUM(s.amount)` soma taxas anuais, não valores pagos. O contrato define `amount` como "Salário anual vigente no período (não é valor pago)" e diz que "somar amount NÃO dá o valor pago". Cada período conta como um ano inteiro, seja de 1 dia (há 178 assim) ou de vários anos. O período vigente também conta inteiro. Exemplo: o 1º do ranking (employee_id 109334) soma 2.553.036 em 18 períodos, e o pro-rata por dias até 2002-08-01 dá cerca de 2.468.860 (−3,3%). Numa auditoria de folha, o valor não fecha.
**Sugestão:** pondere pela duração do período (a data de corte do período vigente é decisão do RH):
```sql
SUM(s.amount * (LEAST(s.to_date, DATE '2002-08-01') - s.from_date) / 365.25) AS compensacao_estimada
```

### 🟡 `salary_full_extract.sql:4` · SR001
SELECT * traz todas as colunas: quebra quando a origem muda e, em bancos colunares, lê colunas que ninguém usa.
**Evidência:** `employees.salary` tem cerca de 2,87 milhões de linhas (596 MB) e é carregada inteira toda noite. Uma coluna nova na origem muda o layout da carga no DW sem aviso.
**Sugestão:** `SELECT employee_id, amount, from_date, to_date FROM employees.salary;`.

### 🔴 `salary_trend_2000_2009.sql:8` · correctness
**Não compila:** "não existe a função round(double precision, integer)". É a mesma causa: `PERCENTILE_CONT` devolve `double precision`.
**Sugestão:** `ROUND((PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY amount))::numeric, 2) AS mediana`.

---

## northwind (postgres) · schema: consultado · contrato: `northwind-vendas` (draft)

### 🟡 `churned_customers_report.sql:6` · SR006
NOT IN com subquery: um único NULL na subquery faz a query retornar zero linhas, sem erro.
**Evidência:** `orders.customer_id` é nullable no banco, e o contrato avisa: "Um único NULL quebra consultas com NOT IN (SELECT customer_id FROM orders)". Hoje há 0 nulos e a query devolve os 2 clientes certos, mas o primeiro pedido sem cliente zera a campanha sem erro.
**Sugestão:** `WHERE NOT EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.customer_id)` (com alias `c` em `customers`).

### 🟡 `employee_sales_performance.sql:2` · correctness
O cabeçalho fala em "pedidos **fechados**" e "ciclo de avaliação **trimestral**", mas a query não filtra nem status nem período. Ela conta os 21 pedidos ainda sem `shipped_date` e soma todo o histórico (1996-07 a 1998-05) em cada avaliação trimestral.
**Sugestão:** `WHERE o.shipped_date IS NOT NULL AND o.order_date >= :inicio_trimestre AND o.order_date < :inicio_trimestre + INTERVAL '3 months'`. Inclua também `e.employee_id` no `GROUP BY`, como em `employee_kpi_1997.sql`.

### 🔵 `employee_sales_performance.sql:7` · correctness
A conta é feita em `real` (float4) sem conversão, e o contrato pede "converta para numeric antes de somar". O resultado sai como `double precision` com ruído (232890.84598203757 em vez de 232890.85). A diferença no total é menor que 0,01, então o efeito hoje é de apresentação.
**Sugestão:** `ROUND(SUM(od.unit_price::numeric * od.quantity * (1 - od.discount::numeric)), 2)`, como em `employee_kpi_1997.sql`.

### 🔴 `freight_cost_by_customer.sql:9` · SR002
Join sem condição ligando `c` (nem ON, nem predicado no WHERE): produto cartesiano.
**Evidência:** são 678 pedidos desde 1997 × 91 clientes = **61.698 linhas**. Cada pedido aparece com o nome de todos os clientes, e qualquer soma de frete sai 91x maior.
**Sugestão:** veja o SQL do próximo achado.

### 🟡 `freight_cost_by_customer.sql:1` · correctness
O cabeçalho diz "Frete **total por cliente**", mas a query lista um pedido por linha, sem `SUM` nem `GROUP BY`. `freight` é `real`, então converta antes de somar (contrato).
**Sugestão:**
```sql
SELECT c.customer_id, c.company_name, ROUND(SUM(o.freight::numeric), 2) AS frete_total, COUNT(*) AS pedidos
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id
WHERE o.order_date >= '1997-01-01'
GROUP BY c.customer_id, c.company_name
ORDER BY frete_total DESC;
```

---

## pagila (postgres) · schema: consultado · contrato: `pagila-locadora` (draft)

### 🟡 `actor_filmography_stats.sql:8` · correctness
`total_filmes` = `COUNT(DISTINCT f.film_id)` só conta filmes que têm cópia em estoque **e** algum aluguel devolvido, por causa dos `JOIN`s internos com `inventory`/`rental` e do `WHERE r.return_date IS NOT NULL`. O contrato diz: "Total de filmes de um ator = COUNT aqui (film_actor)". Resultado: **132 dos 200 atores** aparecem com filmografia menor, 216 filmes omitidos ao todo, numa página pública.
**Sugestão:** conte os filmes em `film_actor` e os aluguéis em separado:
```sql
WITH filmes AS (SELECT actor_id, COUNT(*) AS total_filmes FROM film_actor GROUP BY actor_id),
     alugueis AS (SELECT fa.actor_id, COUNT(r.rental_id) AS total_alugueis
                  FROM film_actor fa JOIN inventory i ON i.film_id = fa.film_id
                  JOIN rental r ON r.inventory_id = i.inventory_id
                  WHERE r.return_date IS NOT NULL GROUP BY fa.actor_id)
SELECT a.first_name || ' ' || a.last_name AS ator, f.total_filmes, COALESCE(al.total_alugueis, 0) AS total_alugueis,
       DENSE_RANK() OVER (ORDER BY COALESCE(al.total_alugueis, 0) DESC) AS posicao_ranking
FROM actor a JOIN filmes f ON f.actor_id = a.actor_id LEFT JOIN alugueis al ON al.actor_id = a.actor_id
ORDER BY posicao_ranking LIMIT 20;
```

### 🔵 `customer_revenue_summary.sql:7` · cardinality
`COUNT(r.rental_id)` vem depois do join 1:N com `payment`, e o contrato registra "1 aluguel tem 2 pagamentos". Esse aluguel é contado duas vezes para o cliente dele. A receita está certa; só `total_alugueis` sai inflado em 1. `GROUP BY c.first_name, c.last_name` sem `customer_id` também juntaria homônimos (hoje não há nenhum).
**Sugestão:** `COUNT(DISTINCT r.rental_id)` e `GROUP BY c.customer_id, c.first_name, c.last_name`.

### 🔵 `customer_revenue_summary.sql:12` · SR005
Função aplicada à coluna no filtro (`EXTRACT(YEAR FROM r.rental_date)`): impede uso de índice/partição.
**Sugestão:** `r.rental_date >= '2022-01-01' AND r.rental_date < '2023-01-01'`.

### 🟡 `monthly_top_customers.sql:1` · correctness
O cabeçalho diz "Ranking **mensal** dos 20 clientes com maior receita em 2022", mas a query agrega o ano inteiro por cliente e faz um único `RANK()` anual (linha 25). Não existe mês no resultado.
**Sugestão:** agregue por `date_trunc('month', r.rental_date)` e use `RANK() OVER (PARTITION BY mes ORDER BY receita DESC)`, filtrando `ranking <= 20` numa query externa (no lugar do `LIMIT 20`).

---

**Notas**
- **Dialeto:** pela pasta de origem (AdventureWorks2025 e StackOverflow2010 → tsql; demais → postgres). O `sql_rules.py` leu todos os arquivos sem `notes`, ou seja, sem trechos ignorados pelo parser.
- **Compilação:** as 26 queries foram validadas pelo plano estimado (`EXPLAIN` / `SHOWPLAN_TEXT`). Só as duas de `db_employees` com `PERCENTILE_CONT` falharam.
- **Sem achado, conferido:** `product_hierarchy_revenue.sql` (agrega por subcategoria antes do join, usa `LineTotal`), `top_artists_revenue.sql` (agrega por faixa antes do join), `employee_kpi_1997.sql` e `northwind/product_revenue_by_category.sql` (convertem `real` para `numeric`; subquery escalar em tabela de 8 linhas), `film_rental_benchmark.sql` (`film.title` não tem UNIQUE, mas o contrato tem a regra `film_titulo_unico`, com 0 duplicados).
- **Não apontado por falta de evidência de intenção:** "relatório semanal" (`film_rental_benchmark.sql`, `salesperson_orders_report.sql`) e "publicado mensalmente" (`department_headcount_salary.sql`) foram lidos como cadência de publicação, não como período do dado. "Trimestral" foi tratado como período, conforme o exemplo da skill. `salary_trend_2000_2009.sql` mede a média dos salários **reajustados** em cada ano (a coluna `funcionarios_com_reajuste` mostra que é intencional), não a média dos salários vigentes no ano. `actor_filmography_stats.sql` exclui os 183 aluguéis em aberto de `total_alugueis`, e "aluguéis gerados" pode ou não incluí-los.
- **Custo das verificações:** só leitura de catálogo e agregações em tabelas de até 600 MB (`employees.salary`, uma varredura por pergunta). `Posts` (6,7 GB) e `Comments` (1,3 GB) **não** foram varridas; o fan-out em `top_users_2009.sql` foi provado pelo schema e pelo contrato, não pelos dados.
- **Correções:** os SQLs sugeridos são para o humano aplicar. Nenhuma query, contrato ou skill foi alterada.
