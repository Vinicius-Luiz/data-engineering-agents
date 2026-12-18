## SQL Review: pipelines/gold/northwind/*.sql (postgres) · 2026-12-03
5 arquivo(s) · 🔴 1 erro(s) · 🟡 3 aviso(s) · 🔵 1 info · schema: consultado em banco northwind (PostgreSQL 16) · contrato: `northwind-vendas` v0.1.0 (draft, ainda não aprovado)
> Revisão feita no dialeto da origem (PostgreSQL), antes de a query virar receita do ouro. A receita em `pipelines/gold/` só traduziu a sintaxe para o DuckDB (nota no fim de cada `.sql`), então os achados de lógica valem nela.

Todas as 5 queries compilam (`EXPLAIN` no banco real). Sem achados: `employee_kpi_1997.sql`, `product_revenue_by_category.sql`.

### 🟡 `churned_customers_report.sql:6` · SR006
NOT IN com subquery: um único NULL na subquery faz a query retornar zero linhas, sem erro.
**Evidência:** `orders.customer_id` é nullable no catálogo (`varchar(5)`, sem `NOT NULL`). Hoje há 0 nulos e a query devolve 2 clientes (FISSA, PARIS), mas a garantia é só a regra `pedido_com_cliente` do contrato (draft, observada nos dados), não o banco. Um pedido sem cliente zera o relatório de reativação em silêncio.
**Sugestão:**
```sql
SELECT c.customer_id, c.company_name, c.country
FROM customers c
WHERE NOT EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.customer_id);
```

### 🟡 `employee_sales_performance.sql:2` · correctness
O cabeçalho declara uso na "avaliação trimestral de RH", mas a query não tem filtro de período: soma toda a base (pedidos de 1996-07-04 a 1998-05-06, cerca de 8 trimestres) em cada funcionário. Ex.: o funcionário 4 aparece com 232.890,85 de receita, o acumulado de quase dois anos, não de um trimestre.
**Sugestão:** parametrizar o trimestre, como faz `employee_kpi_1997.sql`:
```sql
WHERE o.order_date >= :inicio_trimestre AND o.order_date < :inicio_trimestre + INTERVAL '3 months'
```

### 🔵 `employee_sales_performance.sql:11` · cardinality
`GROUP BY e.last_name, e.first_name` agrupa por nome, não por funcionário. `employees` só tem PK em `employee_id`; não há unique em `(last_name, first_name)` (hoje sem homônimos, 9 linhas). Dois funcionários com o mesmo nome teriam pedidos e receita somados numa linha só.
**Sugestão:** `GROUP BY e.employee_id, e.last_name, e.first_name` (e expor `e.employee_id`, como em `employee_kpi_1997.sql`).

### 🟡 `freight_cost_by_customer.sql:4` · correctness
O cabeçalho promete "Frete total por cliente", mas a query devolve uma linha por pedido, sem `SUM` nem `GROUP BY`. Mesmo com o join corrigido, o resultado tem 678 linhas (pedidos) em vez de 88 (clientes com pedido desde 1997). `freight` é um valor por pedido (contrato), então somar por cliente é seguro.
**Sugestão:**
```sql
SELECT c.customer_id, c.company_name, SUM(o.freight::numeric) AS frete_total, COUNT(*) AS pedidos
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id
WHERE o.order_date >= DATE '1997-01-01'
GROUP BY c.customer_id, c.company_name
ORDER BY frete_total DESC;
```

### 🔴 `freight_cost_by_customer.sql:9` · SR002
Produto cartesiano: `c` não tem condição de ligação com o resto da consulta (nem ON, nem predicado no WHERE).
**Evidência:** 678 pedidos desde 1997 × 91 clientes = 61.698 linhas, cada pedido repetido com o nome de todos os clientes. A FK declarada é `orders.customer_id → customers.customer_id`.
**Sugestão:** `FROM orders o JOIN customers c ON c.customer_id = o.customer_id` (query completa no achado anterior).

**Notas:**
- O parser leu todos os arquivos (sem `notes` do `sql_rules.py`).
- `employee_sales_performance.sql:7` soma `real` sem `::numeric`: o PostgreSQL promove para `double precision` e a diferença para a soma em `numeric` fica abaixo de 1 centavo por funcionário (ex.: 232890.84598… vs 232890.85). Não é erro de valor, só falta de `ROUND`; não apontado.
- `product_revenue_by_category.sql:6`: subquery escalar por produto para buscar a categoria funciona (lookup pela PK de `categories`, ≤ 1 linha; `p.category_id` é dependente da PK no `GROUP BY`). Um `LEFT JOIN categories` seria mais legível, mas com 77 produtos não há custo relevante.
- `employee_kpi_1997.sql`: período, granularidade (`employee_id`) e cálculo de receita (`::numeric`, desconto aplicado) conferem com o cabeçalho e com o schema; `COUNT(DISTINCT o.order_id)` neutraliza o fan-out 1:N de `order_details`.
- Interpretação de "avaliação trimestral" como período dos dados segue o exemplo explícito da skill; se for só a cadência do ciclo de RH, o achado de `employee_sales_performance.sql:2` cai.
