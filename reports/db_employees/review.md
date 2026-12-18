## SQL Review: pipelines/gold/db_employees/ (duckdb) · 2026-12-18
6 arquivo(s) · 🔴 2 erro(s) · 🟡 2 aviso(s) · 🔵 1 info · schema: consultado em db_employees (PostgreSQL) · contrato: [db_employees-rh v0.1.0](../../contracts/db_employees/contract.odcs.yaml) (`draft`, ainda não aprovado)

As receitas são as queries do time com a sintaxe traduzida para DuckDB. Todas compilam (`EXPLAIN` no DuckDB sobre a prata). A lógica foi conferida contra o PostgreSQL de origem, com os números medidos lá hoje.

### 🟡 `active_engineers_headcount.sql:4` · correctness
O cabeçalho promete "headcount de engenheiros **ativos** por data de início no cargo", mas o SQL não filtra o cargo vigente (`t.to_date = '9999-01-01'`) e não conta nada: devolve uma lista de 100 cargos. O contrato diz que `title` guarda o histórico e que, "para atual, filtre to_date = '9999-01-01'". Sem o filtro, o universo da query são 227.881 cargos de engenharia de 150.888 pessoas; ativos são 120.510. Hoje o efeito não aparece nas 100 linhas (o `ORDER BY from_date DESC` pega cargos de 2002-07-28 a 2002-08-01, todos vigentes), mas é coincidência de ordenação: qualquer mudança no `ORDER BY` ou no `LIMIT` traz ex-engenheiros e a mesma pessoa duas vezes (Engineer → Senior Engineer).
**Sugestão:** filtrar o vigente e, se o pedido é headcount, contar:
```sql
SELECT t.from_date AS cargo_desde, COUNT(*) AS engenheiros_ativos
FROM employees.title t
WHERE t.title LIKE '%Engineer%' AND t.to_date = '9999-01-01'
GROUP BY t.from_date
ORDER BY t.from_date DESC;
```

### 🔵 `active_engineers_headcount.sql:11` · SR007
LIKE com curinga no início (`'%Engineer%'`): varre a tabela toda.
**Evidência:** `title` tem 443.308 linhas (44 MB) e só 7 cargos distintos; a varredura é barata. Se a lista de cargos for fixa, `t.title IN ('Assistant Engineer', 'Engineer', 'Senior Engineer')` é mais claro.

### 🔴 `department_headcount_salary.sql:11` · cardinality
O join com `department_employee` não filtra a lotação vigente (`de.to_date = '9999-01-01'`). Quem mudou de departamento entra no antigo e no atual; quem tem salário vigente mas a lotação encerrada entra no departamento que deixou. O `COUNT(DISTINCT e.id)` só elimina duplicatas dentro do mesmo departamento. A PK de `department_employee` é `(employee_id, department_id)`, e o contrato define vigente como `to_date = '9999-01-01'`.
**Evidência (PostgreSQL, 2026-12-18):** o painel soma **229.450** funcionários nos 7 departamentos; com o filtro, **207.114** (igual às 207.114 lotações vigentes). São **22.336 a mais**: 13.349 pessoas contadas também no departamento anterior e 8.987 cuja única lotação já terminou. Por departamento, de 42.000 para 37.701 em Sales e de 68.392 para 61.386 em Development. O salário médio também muda um pouco, porque o salário atual dessas pessoas entra na média do departamento antigo (Sales: 88.842,16 → 88.852,97).
**Sugestão:** a mesma regra de `department_salary_benchmark.sql`, que já está certa:
```sql
JOIN employees.department_employee de ON de.department_id = d.id
                                     AND de.to_date = '9999-01-01'
```

### 🔴 `employee_total_compensation.sql:9` · correctness
O cabeçalho promete a "compensação total paga" para auditoria de folha, mas `SUM(s.amount)` soma o valor de cada período como se fosse um pagamento. O contrato descreve `amount` como "valor do salário vigente no período (provável taxa anual; não é valor pago). Não aditivo entre períodos". A soma conta cada período como um ano inteiro, inclusive o vigente, que não terminou (`to_date = '9999-01-01'`), e os curtos (49.751 períodos fechados têm menos de 300 dias).
**Evidência:** para o primeiro do ranking (employee_id 109334), a soma dá 2.553.036; ponderando cada período pelos dias de duração, com o vigente cortado em 2002-08-01 (último `from_date` do banco), dá 2.470.551. O ranking e os valores mudam.
**Sugestão:** o humano precisa confirmar o significado de `amount` (pendência do contrato). Se for taxa anual:
```sql
SUM(s.amount * (LEAST(s.to_date, DATE '2002-08-01') - s.from_date) / 365.0) AS compensacao_estimada
```
(a data de corte também é decisão do humano).

### 🟡 `salary_full_extract.sql:4` · SR001
SELECT * traz todas as colunas: quebra quando a origem muda e, em bancos colunares, lê colunas que ninguém usa.
**Evidência:** `employees.salary` tem 2.844.047 linhas (596 MB) e é lida inteira toda noite, embora o último `from_date` seja 2002-08-01. Liste `employee_id, amount, from_date, to_date`.

**Notas:**
- `department_salary_benchmark.sql` e `salary_trend_2000_2009.sql`: sem achados. O benchmark filtra lotação e salário vigentes e conta 207.114 pessoas, o mesmo número do headcount corrigido.
- `salary_trend_2000_2009.sql`: os dados de salário vão só até 2002-08-01, então a série "2000 a 2009" tem 3 anos (255.785, 247.652 e 140.930 registros), e 2002 está incompleto. O SQL faz o que o cabeçalho diz; a cobertura é limite do dado (vai para o humano, não é achado).
- No PostgreSQL de origem, `ROUND(PERCENTILE_CONT(...), 2)` não compila (`round(double precision, integer)` não existe) em `department_salary_benchmark.sql` e `salary_trend_2000_2009.sql`. Nas receitas (DuckDB) compila. Só importa se alguém rodar essas queries direto no banco: lá precisam de `::numeric`.
- Os dois painéis de departamento ignoram os 33.010 funcionários com salário vigente e sem lotação vigente, e os departamentos d008, d009 e d010 (sem nenhuma lotação). É problema conhecido do contrato, não da query.
- `active_engineers_headcount.sql` e `employee_total_compensation.sql` levam nome e sobrenome (`classification: restricted` no contrato) para relatórios de diretoria e auditoria. Não é achado: só confirme que esse público pode ver nomes.
