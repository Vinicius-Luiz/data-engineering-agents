# Índice dos contratos

Gerado por `tools/contract_index.py`, não edite. Para responder sobre os dados, ache aqui a tabela do ouro e abra só o contrato dela.

## Ouro (consumo): um contrato por tabela

| Tabela | Banco | O que tem | Status | Contrato |
|---|---|---|---|---|
| `product_hierarchy_revenue` | AdventureWorks2025 | Receita por subcategoria dentro de cada categoria, com ranking interno. | draft | [contrato](AdventureWorks2025/gold/product_hierarchy_revenue.odcs.yaml) |
| `product_revenue_by_category` | AdventureWorks2025 | Top 10 produtos por receita, com categoria e subcategoria. | draft | [contrato](AdventureWorks2025/gold/product_revenue_by_category.odcs.yaml) |
| `salesperson_annual_kpi` | AdventureWorks2025 | KPIs anuais de vendedores em 2023: receita, pedidos, ticket médio e ranking. | draft | [contrato](AdventureWorks2025/gold/salesperson_annual_kpi.odcs.yaml) |
| `salesperson_orders_report` | AdventureWorks2025 | Pedidos de vendedores desde 2023, com a receita. | draft | [contrato](AdventureWorks2025/gold/salesperson_orders_report.odcs.yaml) |
| `territory_sales_summary` | AdventureWorks2025 | Pedidos, receita e frete por território. | draft | [contrato](AdventureWorks2025/gold/territory_sales_summary.odcs.yaml) |
| `artists_catalog_coverage` | chinook | Artistas do catálogo sem nenhuma venda. | draft | [contrato](chinook/gold/artists_catalog_coverage.odcs.yaml) |
| `genre_revenue_breakdown` | chinook | Receita e faturas por gênero. | draft | [contrato](chinook/gold/genre_revenue_breakdown.odcs.yaml) |
| `top_artists_revenue` | chinook | Top 10 artistas por receita acumulada. | draft | [contrato](chinook/gold/top_artists_revenue.odcs.yaml) |
| `unsold_tracks_audit` | chinook | Faixas do catálogo nunca vendidas. | draft | [contrato](chinook/gold/unsold_tracks_audit.odcs.yaml) |
| `active_engineers_headcount` | db_employees | Engenheiros ativos (cargo de engenharia vigente) com a data de início no cargo. | active | [contrato](db_employees/gold/active_engineers_headcount.odcs.yaml) |
| `department_headcount_salary` | db_employees | Headcount e salário médio ATUAL por departamento (lotação e salário vigentes). | active | [contrato](db_employees/gold/department_headcount_salary.odcs.yaml) |
| `department_salary_benchmark` | db_employees | Benchmark do salário vigente por departamento: média, mediana, mínimo e máximo de quem tem lotação vigente. | active | [contrato](db_employees/gold/department_salary_benchmark.odcs.yaml) |
| `employee_total_compensation` | db_employees | Compensação total por funcionário, para auditoria. | active | [contrato](db_employees/gold/employee_total_compensation.odcs.yaml) |
| `salary_full_extract` | db_employees | Extração completa da tabela de salários para a carga noturna do DW. | active | [contrato](db_employees/gold/salary_full_extract.odcs.yaml) |
| `salary_trend_2000_2009` | db_employees | Evolução anual do salário de 2000 a 2009, por ano de início do período. | active | [contrato](db_employees/gold/salary_trend_2000_2009.odcs.yaml) |
| `customer_total_spend_with_freight` | northwind | Total gasto por cliente: produtos, frete e soma dos dois. | draft | [contrato](northwind/gold/customer_total_spend_with_freight.odcs.yaml) |
| `late_shipment_rate_by_shipper` | northwind | Taxa de atraso no envio por transportadora, sobre os pedidos já enviados. | draft | [contrato](northwind/gold/late_shipment_rate_by_shipper.odcs.yaml) |
| `monthly_category_performance` | northwind | Receita, participação, ranking, variação e acumulado por categoria e mês. | draft | [contrato](northwind/gold/monthly_category_performance.odcs.yaml) |
| `monthly_net_revenue` | northwind | Receita líquida (itens com desconto, sem frete), pedidos e clientes por mês. | draft | [contrato](northwind/gold/monthly_net_revenue.odcs.yaml) |
| `products_needing_restock` | northwind | Produtos ativos cujo estoque somado ao que está em pedido fica abaixo do ponto de reposição. | draft | [contrato](northwind/gold/products_needing_restock.odcs.yaml) |
| `revenue_by_product_category` | northwind | Receita e unidades vendidas por categoria, só de produtos ativos. | draft | [contrato](northwind/gold/revenue_by_product_category.odcs.yaml) |
| `revenue_by_ship_country` | northwind | Pedidos, clientes, receita líquida e frete por país de destino, em todo o histórico. | draft | [contrato](northwind/gold/revenue_by_ship_country.odcs.yaml) |
| `salesperson_performance` | northwind | Pedidos, clientes atendidos e receita líquida por vendedor, em todo o histórico. | draft | [contrato](northwind/gold/salesperson_performance.odcs.yaml) |
| `actor_filmography_stats` | pagila | Top 20 atores por aluguéis, com a filmografia completa (total de filmes) e a posição no ranking. | draft | [contrato](pagila/gold/actor_filmography_stats.odcs.yaml) |
| `customer_revenue_summary` | pagila | Aluguéis e receita por cliente em 2022. | draft | [contrato](pagila/gold/customer_revenue_summary.odcs.yaml) |
| `film_rental_benchmark` | pagila | Filmes com aluguéis acima da média por filme. | draft | [contrato](pagila/gold/film_rental_benchmark.odcs.yaml) |
| `monthly_top_customers` | pagila | Ranking mensal dos 20 clientes com maior receita em 2022. | draft | [contrato](pagila/gold/monthly_top_customers.odcs.yaml) |
| `top_users_2009` | StackOverflow2010 | Top 20 usuários mais engajados em 2009: pontuação dos posts e comentários recebidos; usuários sem post também devem aparecer. | draft | [contrato](StackOverflow2010/gold/top_users_2009.odcs.yaml) |

## Origem, bronze e prata: um contrato por banco

Entrada dos jobs do lake. Consulte só quando o ouro não responde.

| Banco | Tabelas | Status | Contrato |
|---|---|---|---|
| AdventureWorks2025 | SalesOrderHeader, SalesOrderDetail, SalesPerson, SalesTerritory, Product, ProductSubcategory, ProductCategory, Person | draft | [contrato](AdventureWorks2025/contract.odcs.yaml) |
| chinook | artist, album, genre, track, invoice_line, playlist_track | draft | [contrato](chinook/contract.odcs.yaml) |
| db_employees | department, department_employee, employee, salary, title | active | [contrato](db_employees/contract.odcs.yaml) |
| northwind | orders, order_details, products, categories, customers, employees, employee_territories, territories, region, shippers, suppliers, customer_demographics, customer_customer_demo, us_states | active | [contrato](northwind/contract.odcs.yaml) |
| pagila | actor, film_actor, film, inventory, rental, customer, payment | draft | [contrato](pagila/contract.odcs.yaml) |
| StackOverflow2010 | Users, Posts, Comments | draft | [contrato](StackOverflow2010/contract.odcs.yaml) |
