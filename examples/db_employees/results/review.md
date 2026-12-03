## SQL Review: examples/db_employees (postgres) · 2026-12-03
6 arquivo(s) · 🔴 4 erro(s) · 🟡 3 aviso(s) · 🔵 1 info · schema: consultado em banco db_employees (PostgreSQL 16.6) · contrato: `db_employees-rh` v0.1.0 (draft, ainda não aprovado)

### 🟡 `active_engineers_headcount.sql:10` · correctness
O cabeçalho (linha 1) declara "engenheiros **ativos**", mas o join com `employees.title` não filtra o cargo vigente (`t.to_date = '9999-01-01'`, definição de vigente no contrato `db_employees-rh`, draft). Sem o filtro, entram cargos antigos e de quem já saiu: das 227.881 linhas com `%Engineer%`, 107.371 não são vigentes (150.888 pessoas, só 120.510 ativas). Hoje as 100 linhas mais recentes calham de ser todas vigentes, mas isso depende da ordenação, não da query.
**Sugestão:** `JOIN employees.title t ON t.employee_id = e.id AND t.to_date = '9999-01-01'`.

### 🟡 `active_engineers_headcount.sql:4` · correctness
O cabeçalho declara um **headcount por data de início no cargo**, mas a query lista pessoas (`e.id`, nome) e corta em `LIMIT 100`: devolve 100 de 120.510 engenheiros ativos, sem contagem alguma.
**Sugestão:**
```sql
SELECT t.from_date AS cargo_desde, COUNT(*) AS headcount
  FROM employees.title t
 WHERE t.to_date = '9999-01-01'
   AND t.title IN ('Assistant Engineer', 'Engineer', 'Senior Engineer')
 GROUP BY t.from_date
 ORDER BY t.from_date DESC;
```

### 🔵 `active_engineers_headcount.sql:11` · SR007
LIKE com curinga no início (`'%Engineer%'`): varre a tabela toda.
**Evidência:** `title.title` tem 7 valores distintos e nenhum índice próprio (só a PK `(employee_id, title, from_date)`); `title IN ('Assistant Engineer', 'Engineer', 'Senior Engineer')` dá o mesmo resultado e é explícito.

### 🔴 `department_headcount_salary.sql:9` · correctness
O cabeçalho pede headcount e salário médio **atual** por departamento, mas o join com `employees.department_employee` não filtra a lotação vigente (`de.to_date = '9999-01-01'`, como define o contrato `db_employees-rh`, draft). Quem tem salário vigente é contado em **todos** os departamentos por onde passou: 13.349 funcionários aparecem em 2 ou mais departamentos e o total soma 229.450 contra 207.114 lotações atuais (+22.336, +10,8%; ex.: Development 68.392 × 61.386). A média também desloca (Human Resources 63.795,02 × 63.921,90). O join com `employees.employee` (linha 10) não acrescenta nada: `de.employee_id` já é FK para `employee.id`.
**Sugestão:**
```sql
JOIN employees.department_employee de ON de.department_id = d.id AND de.to_date = '9999-01-01'
JOIN employees.salary               s ON s.employee_id = de.employee_id AND s.to_date = '9999-01-01'
```
e `COUNT(DISTINCT de.employee_id)`.

### 🔴 `department_salary_benchmark.sql:18` · correctness
Não compila no banco: `não existe a função round(double precision, integer)`. `PERCENTILE_CONT` devolve `double precision`, e o `ROUND(x, 2)` do PostgreSQL só existe para `numeric`. A query inteira falha. O resto está certo: filtra lotação e salário vigentes.
**Sugestão:** `ROUND((PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY sa.amount))::numeric, 2) AS mediana`.

### 🔴 `employee_total_compensation.sql:8` · correctness
`SUM(s.amount)` soma as **taxas salariais** de cada período, não o valor pago. O contrato `db_employees-rh` (draft) define `amount` como "valor do salário vigente no período (provável taxa anual; não é valor pago). Não aditivo entre períodos". O total só se aproxima do pago quando todo período dura exatamente 1 ano; os períodos curtos e o vigente (aberto até `9999-01-01`) entram como um ano cheio. Nos 3 primeiros do ranking, a soma excede o rateio por dias em 3% a 6% (109334: 2.553.036 × 2.470.551, com corte em 2002-08-01, a última data dos dados), e a ordem do ranking pode mudar. Além disso, o cabeçalho fala em "cada funcionário" para auditoria, e o `LIMIT 20` (linha 13) devolve só 20 de 300.024.
**Sugestão:** confirme com o dono que `amount` é anual e ratear pelo período:
```sql
SUM(s.amount * (LEAST(s.to_date, CURRENT_DATE) - s.from_date) / 365.0) AS compensacao_total
```
(ou a data de corte que o RH definir para o período vigente), e tire o `LIMIT 20` se a auditoria é de todos.

### 🟡 `salary_full_extract.sql:4` · SR001
SELECT * traz todas as colunas: quebra quando a origem muda e, em bancos colunares, lê colunas que ninguém usa.
**Evidência:** hoje são 4 colunas (`employee_id, amount, from_date, to_date`, as mesmas do contrato); uma coluna nova no banco muda o layout da carga noturna no DW sem aviso. Liste as 4.

### 🔴 `salary_trend_2000_2009.sql:8` · correctness
Não compila no banco: `não existe a função round(double precision, integer)` (mesma causa: `PERCENTILE_CONT` devolve `double precision`). A série inteira falha.
**Sugestão:** `ROUND((PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY amount))::numeric, 2) AS mediana`.

**Notas:**
- Dados, não SQL (do `description.limitations` do contrato): `department_employee` não tem nenhuma lotação para d008 (Logistic), d009 (Customers Relationship) e d010 (Architecture), e 33.010 dos 240.124 funcionários com salário vigente não têm lotação vigente. `department_headcount_salary.sql` e `department_salary_benchmark.sql` omitem esses 3 departamentos e essas pessoas sem erro (joins internos). Corrigir a carga, não a query.
- `salary_trend_2000_2009.sql`: o SQL implementa o período declarado, mas os dados de `salary.from_date` terminam em 2002-08-01. A "série 2000-2009" terá 3 pontos (2000, 2001 e 2002 parcial, com 140.930 linhas contra ~250 mil nos anos cheios). Vale avisar a área financeira antes de alimentar o modelo de projeção.
- `salary_full_extract.sql`: extração completa (2,84 mi linhas, 596 MB) toda noite de uma tabela sem mudanças desde 2002. Carga incremental é decisão do pipeline; não apontado.
- `employee_total_compensation.sql`: a natureza anual de `amount` é inferida (períodos de ~1 ano, valores de 38.623 a 158.220) e está pendente de confirmação no contrato.
- Compilação verificada com `EXPLAIN` (sem executar) nos 6 arquivos; as regras determinísticas (`sql_rules.py`) não deixaram trechos sem leitura.
