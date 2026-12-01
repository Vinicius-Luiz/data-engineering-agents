# SQL Review: `examples/` · 2026-12-01 (2ª rodada, com permissões completas)

Revisão das 24 queries de `examples/` (exceto `stackoverflow/`, que tem a sua [AUDITORIA.md](stackoverflow/AUDITORIA.md)), seguindo o fluxo completo do `ROUTE.md`: `db-connect` → `db-explore-schema` → `sql-review` + `sql-explain-plan` → `db-monitor-queries`. Toda afirmação sobre cardinalidade, NULL ou volume foi confirmada no banco de origem com o usuário `agent` (read-only), e toda query teve o plano estimado pedido ao banco.

**24 arquivos · 🔴 8 erros · 🟡 8 avisos · 🔵 7 info · 6 queries sem problemas**

| Banco | Engine | Arquivos | 🔴 | 🟡 | 🔵 |
|---|---|---|---|---|---|
| AdventureWorks2025 | SQL Server | 5 | 1 | 2 | 0 |
| chinook | PostgreSQL | 4 | 1 | 1 | 1 |
| db_employees | PostgreSQL | 6 | 4 | 3 | 2 |
| northwind | PostgreSQL | 5 | 1 | 2 | 1 |
| pagila | PostgreSQL | 4 | 1 | 0 | 3 |

**Sem achados:** `product_hierarchy_revenue`, `product_revenue_by_category` (AW e northwind), `top_artists_revenue`, `employee_kpi_1997` e `film_rental_benchmark`.

**O que mudou em relação à 1ª rodada:** o `EXPLAIN` revelou que `department_salary_benchmark` (antes "sem achados") e `salary_trend_2000_2009` **não compilam**. Com `VIEW ANY DEFINITION`, a fórmula de `TotalDue` foi lida direto do catálogo. Foram acrescentadas as seções de planos e de monitoramento.

---

## AdventureWorks2025 (tsql)

### 🔴 `salesperson_orders_report.sql:9` · SR002 (confirmado pelo volume)
`SalesOrderHeader`, `Person` e `SalesPerson` estão separados por vírgula, e o `WHERE` só filtra a data: nada liga as tabelas. São **29.773 pedidos × 19.972 pessoas × 17 vendedores ≈ 10,1 bilhões de linhas**. A query não termina e, se terminasse, cada pedido apareceria com todos os vendedores.
**Sugestão:**
```sql
FROM Sales.SalesOrderHeader soh
JOIN Sales.SalesPerson sp ON sp.BusinessEntityID = soh.SalesPersonID
JOIN Person.Person      p  ON p.BusinessEntityID  = sp.BusinessEntityID
WHERE soh.OrderDate >= '20230101';
```

### 🟡 `territory_sales_summary.sql:8` · correctness
`TotalDue` é coluna calculada: `isnull(([SubTotal]+[TaxAmt])+[Freight],(0))` (lida em `sys.computed_columns`; somas: 109,8 mi + 10,2 mi + 3,2 mi = 123,2 mi). A coluna `receita_total` já inclui o frete, que a linha 9 mostra de novo como `frete_total`. No relatório ao CFO, o frete aparece duas vezes, e a "receita" fica 12% acima das vendas por incluir impostos.
**Sugestão:** `SUM(soh.SubTotal) AS receita_total` (receita de vendas), mantendo `frete_total` à parte.

### 🟡 `salesperson_annual_kpi.sql:8` · correctness
A mesma causa: `receita_total` e `ticket_medio` usam `TotalDue`, que inclui impostos e frete. O dashboard de Sales Performance compara vendedores por um valor que mistura frete e tributo.
**Sugestão:** `SUM(soh.SubTotal)` na CTE `vendas_2023`.

---

## chinook (postgres)

### 🔴 `genre_revenue_breakdown.sql:10` · cardinality
`playlist_track` tem PK `(playlist_id, track_id)`: uma faixa entra em várias playlists. Hoje, **todas as 3.503 faixas** estão em mais de uma. O join multiplica cada venda pelo número de playlists da faixa, e a receita total sai **5.738,28 em vez de 2.328,60** (2,46 vezes). O comentário fala em "playlists ativas", mas `playlist` não tem coluna que indique isso (só `playlist_id` e `name`).
**Sugestão:** remover o join com `playlist_track` (receita por gênero não depende de playlist). Validado: a soma volta a 2.328,60. Se a regra de "playlist ativa" for real, ela precisa de uma coluna no modelo e de um `EXISTS`, não de um join.

### 🔵 `artists_catalog_coverage.sql:6` · SR006 (rebaixado pelo schema)
A regra aponta `NOT IN` com subquery, mas `album.artist_id` é `NOT NULL`: o risco de NULL não existe hoje.
**Sugestão:** `NOT EXISTS` mesmo assim, por robustez, caso a coluna mude.

### 🟡 `unsold_tracks_audit.sql:4` · SR001
`SELECT t.*`: liste as colunas que a auditoria de catálogo usa.

---

## db_employees (postgres)

### 🔴 `department_salary_benchmark.sql:18` · correctness (não compila)
`ERRO: não existe a função round(double precision, integer)`. `PERCENTILE_CONT` devolve `double precision`, e no PostgreSQL o `ROUND(x, 2)` só aceita `numeric`. **A query não roda**, então o processo de bandas salariais não recebe dados. O resto da lógica está correto (é a única query de departamento que filtra a vigência certo).
**Sugestão:** `ROUND((PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY sa.amount))::numeric, 2)`. Validado com `EXPLAIN`: compila (custo 112.502).

### 🔴 `salary_trend_2000_2009.sql:8` · correctness (não compila)
O mesmo erro, na linha da mediana: `ROUND(PERCENTILE_CONT(...), 2)` sem cast.
**Sugestão:** `ROUND((PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY amount))::numeric, 2)`. Validado com `EXPLAIN`: compila (custo 192.986). Veja também o aviso de semântica abaixo.

### 🔴 `active_engineers_headcount.sql:11` · correctness
"Ativos" sem filtro de vigência: `title` guarda o histórico (`from_date`/`to_date`). Há **227.881** registros de título com "Engineer", contra **120.510** cargos vigentes (`to_date = '9999-01-01'`). Além disso, o relatório é de **headcount**, mas a query lista 100 linhas (`LIMIT 100`) em vez de contar.
**Sugestão:**
```sql
SELECT t.title, COUNT(DISTINCT t.employee_id) AS headcount
FROM employees.title t
WHERE t.title LIKE '%Engineer%' AND t.to_date = '9999-01-01'
GROUP BY t.title;
```

### 🔴 `department_headcount_salary.sql:9` · correctness
O salário é filtrado como vigente (linha 12), mas o vínculo com o departamento não: `department_employee` guarda o histórico. Quem trocou de área conta nas duas. Development sai com **68.392** contra **61.386** atuais (+11%), e o salário médio mistura ex-membros.
**Sugestão:** `AND de.to_date = '9999-01-01'` no join da linha 9. É o que `department_salary_benchmark.sql` já faz corretamente.

### 🟡 `employee_total_compensation.sql:8` · correctness
`salary.amount` é um salário **anual vigente num período** (PK `(employee_id, from_date)`), não um valor pago. `SUM(amount)` soma as taxas anuais, e o período atual (`to_date = '9999-01-01'`) conta como um ano inteiro. Para o funcionário 10001: a query dá 1.281.612, e o pago estimado pela duração dos períodos dá 1.201.580 (−6%). O comentário diz "compensação total paga" para auditoria de folha.
**Sugestão:** `SUM(amount * (LEAST(to_date, <data de corte>) - from_date) / 365.25)`, com a data de corte explícita.

### 🟡 `salary_trend_2000_2009.sql:5` · correctness
Agrupar por `EXTRACT(YEAR FROM from_date)` mede os salários **que começaram** em cada ano (reajustes), não o salário médio vigente no ano. O nome da coluna (`funcionarios_com_reajuste`) reconhece isso, mas o comentário diz que a série é a "evolução anual do salário médio" para um modelo de projeção. A série fica enviesada.
**Sugestão:** para salário vigente no ano, filtrar `from_date <= '<ano>-12-31' AND to_date > '<ano>-12-31'` para cada ano (via `generate_series`).

### 🟡 `salary_full_extract.sql:4` · SR001
`SELECT *` numa carga noturna para o DW: se a origem ganhar uma coluna, a carga quebra ou muda sem aviso. Liste as colunas.

### 🔵 `salary_full_extract.sql:5` · performance
Extração completa de `employees.salary` toda noite: 2,87 mi linhas e 596 MB. Como a PK é `(employee_id, from_date)`, a carga pode ser incremental (linhas com `from_date` ou `to_date` alterados desde a última execução).

### 🔵 `active_engineers_headcount.sql:11` · SR007
`LIKE '%Engineer%'`: varre `title` (443 mil linhas). Aceitável aqui; se a lista de cargos é fixa, use `title IN (...)`.

---

## northwind (postgres)

### 🔴 `freight_cost_by_customer.sql:9` · SR002 (confirmado pelo volume)
`orders, customers` sem condição de ligação: o `WHERE` só filtra a data. Gera **678 × 91 = 61.698 linhas** em vez de 678, com cada pedido atribuído a todos os clientes. O comentário pede o frete total **por cliente**, e a query nem agrega.
**Sugestão:**
```sql
SELECT c.company_name, SUM(o.freight) AS frete_total
FROM orders o JOIN customers c ON c.customer_id = o.customer_id
WHERE o.order_date >= '1997-01-01'
GROUP BY c.customer_id, c.company_name;
```

### 🟡 `churned_customers_report.sql:6` · SR006
`orders.customer_id` é **nullable**. Hoje não há NULL, e a query acerta os 2 clientes, mas um único pedido sem cliente zeraria a base da campanha de reativação, sem erro.
**Sugestão:** `WHERE NOT EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.customer_id)`.

### 🟡 `employee_sales_performance.sql:9` · correctness
O relatório é para o **ciclo trimestral** de avaliação, mas não há filtro de período: soma toda a história (1996-07 a 1998-05). Ele também agrupa por nome, sem `employee_id` (sem homônimos hoje, mas frágil).
**Sugestão:** filtrar o trimestre avaliado e agrupar por `e.employee_id`.

### 🔵 `employee_sales_performance.sql:7` · correctness
`unit_price` e `discount` são `real` (ponto flutuante): a soma acumula erro de arredondamento em valores monetários. `employee_kpi_1997.sql` já converte para `numeric`; faça o mesmo.

---

## pagila (postgres)

### 🔴 `actor_filmography_stats.sql:15` · correctness
`WHERE r.return_date IS NOT NULL`, somado aos `JOIN` com `inventory` e `rental`, faz `total_filmes` contar só os filmes que **já tiveram um aluguel devolvido**. **132 dos 200 atores** saem com o total de filmes errado (até 5 a menos), e os 183 aluguéis em aberto ficam fora de `total_alugueis`. A página é **pública**.
**Sugestão:** contar filmes direto de `film_actor`. Ex.: Gina Degeneres tem 42 filmes. Contar aluguéis numa CTE separada, sem filtrar devoluções (ou explicar no rótulo que são aluguéis concluídos).

### 🔵 `customer_revenue_summary.sql:12` · SR005
`EXTRACT(YEAR FROM r.rental_date) = 2022` impede o uso de índice. Use `rental_date >= '2022-01-01' AND rental_date < '2023-01-01'`.

### 🔵 `customer_revenue_summary.sql:7` · cardinality
`COUNT(r.rental_id)` depois do join com `payment`: um aluguel com dois pagamentos conta duas vezes (1 caso hoje). Use `COUNT(DISTINCT r.rental_id)`. Agrupe também por `c.customer_id`, não pelo nome.

### 🔵 `monthly_top_customers.sql:1` · readability
O comentário e o nome do arquivo dizem "ranking **mensal**", mas a query agrega o **ano** de 2022, sem dimensão de mês. O cálculo está correto. Se o dashboard espera mês, falta `date_trunc('month', r.rental_date)` no `GROUP BY` e no `PARTITION BY`; se não, ajuste o rótulo.

---

## Planos de execução (`sql-explain-plan`, estimados)

| Query | Custo | O que o plano mostra |
|---|---|---|
| AW `salesperson_orders_report` | **28.556** (as outras do AW: 0,6 a 1,8) | `Nested Loops` sem predicado entre três scans; **1,01 × 10¹⁰ linhas** estimadas |
| northwind `freight_cost_by_customer` | 800 | `Nested Loop` sem condição: 679 × 91 = 61.789 linhas |
| chinook `genre_revenue_breakdown` | 873 | O `Hash Join` com `playlist_track` leva 2.240 vendas a 5.573 linhas (a multiplicação aparece no próprio plano) |
| db_employees `department_headcount_salary` | 129.448 | `Parallel Seq Scan` em `salary` (596 MB) para achar ~240 mil salários vigentes (8%) |
| db_employees `employee_total_compensation` | 331.802 | Lê `salary` inteira e ordena 300 mil funcionários para devolver 20. Inerente ao pedido (histórico completo) |
| pagila `customer_revenue_summary` | 826 | **Varre as 7 partições** de `payment`: o filtro de ano está em `rental`, então não há *partition pruning* |
| pagila `actor_filmography_stats` | 11.824 | Junta 86 mil linhas ator × aluguel antes de agregar. Aceitável no volume atual |

**Possível ajuste** (só se `department_headcount_salary` virar rotina): um índice parcial para o salário vigente, a aplicar por você:
```sql
-- Motivo: Parallel Seq Scan em employees.salary (2,87 mi linhas, 596 MB) para filtrar 8% (to_date = '9999-01-01').
-- Efeito esperado: Index Only Scan no índice parcial (~240 mil linhas) em vez de varrer a tabela.
CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_salary_vigente
    ON employees.salary (employee_id) INCLUDE (amount) WHERE to_date = '9999-01-01';
```
No AdventureWorks, o otimizador pediu um índice em `SalesOrderHeader (OrderDate, SalesPersonID)` (impacto 82%). Mas foi 1 busca, numa tabela de 31 mil linhas e com custo 0,65: **não vale a pena**.

## Monitoramento (`db-monitor-queries`)

| Servidor | Fonte | O que mostra |
|---|---|---|
| SQL Server (no ar desde 25/11) | Query Store do AdventureWorks | Só as consultas de verificação desta revisão e o trigger de DDL disparado pelo script de setup. **Não há carga real** |
| SQL Server | Índices sem uso | 43 no AdventureWorks. Esperado num banco sem uso, não acionável |
| PostgreSQL | `pg_stat_statements` (extensão no `db_employees`, vale para o servidor inteiro) | Carga dos bancos (`INSERT`s) e as consultas desta revisão. **Não há carga real** |
| PostgreSQL | `pg_stat_user_tables` | `db_employees`, `pagila` e `northwind` com `n_live_tup = 0` e sem `autoanalyze`: contadores zerados, não tabelas vazias (o `reltuples` está correto) |

**Conclusão:** o monitoramento funciona nos dois servidores, mas os bancos são de exemplo e não têm uso real, então ainda não há ranking de queries pesadas. Para testar de verdade essa parte, execute as queries de `examples/` algumas vezes (ou rode uma carga) e peça de novo "use db-monitor-queries".

---

**Notas**
- **Permissões:** completas nos dois servidores (6 bancos SQL Server, 9 PostgreSQL). Nenhum grant faltando.
- **Dialetos usados:** `tsql` para o AdventureWorks e `postgres` para os demais. Nenhum trecho deixou de ser lido pelo parser.
- **Correções validadas no banco:** gênero (soma volta a 2.328,60), engenheiros ativos (120.510), filmes por ator (via `film_actor`), cast do `PERCENTILE_CONT` (as duas queries compilam).
