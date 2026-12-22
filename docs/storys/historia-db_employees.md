# A empresa que tinha 22 mil funcionários a mais

*Uma história de uso real dos agentes no banco `db_employees` (PostgreSQL) e no seu lake (bronze, prata e ouro, no DuckDB). Os números foram conferidos em cada camada.*

## O problema

Todo mês o RH publica um painel com o número de funcionários (headcount) e o salário médio de cada departamento. Somando os sete departamentos, a empresa tem **229.450** pessoas.

Só que o banco tem **207.114** pessoas lotadas hoje. Sobram 22 mil.

Os agentes começaram sem saber nada do banco nem do painel. O roteiro foi: conhecer o banco, ler o contrato, conferir o dado em cada camada e só então revisar a query.

## 1. Conhecer o banco

O `db-explore-schema` leu o catálogo do banco, sem varrer os dados. Duas coisas chamaram a atenção.

Primeiro, o cadastro de funcionários não diz quem está ativo. Não há data de desligamento.

Segundo, as tabelas guardam histórico. Cada lotação (o departamento em que a pessoa trabalha) tem uma data de início e uma de fim. A lotação atual é a que termina em `9999-01-01`. Quem já mudou de departamento tem uma linha para cada um.

Ou seja: quem conta pessoas por departamento sem filtrar a lotação atual conta todo mundo que já passou por lá.

## 2. O que o contrato promete

O banco tem um contrato de dados, [contract.odcs.yaml](../../contracts/db_employees/contract.odcs.yaml). Ele descreve as tabelas, as regras que os dados devem cumprir e como usá-los. O mesmo contrato vale para a origem, a bronze e a prata.

O `contract-generate` escreveu um contrato do zero, à parte, para ver se o atual ainda descreve o banco. Bateu.

A frase que importa aqui está no próprio contrato: para "atual" ou "ativo", filtre por `to_date = '9999-01-01'`.

## 3. O dado chega inteiro até a prata

O `contract-check` transforma o contrato em SQL e roda em cada camada:

| camada | colunas fora do contrato | regras | linhas |
|---|---:|---:|---|
| origem (PostgreSQL) | 0 | 17/17 | — |
| bronze (cópia da origem) | 0 | 22/22 | iguais à origem nas 5 tabelas |
| prata (dado limpo) | 0 | 22/22 | iguais à bronze nas 5 tabelas |

A limpeza da prata não precisou mudar nenhum valor. Nas três camadas há os mesmos **207.114** lotados hoje e **240.124** pessoas com salário atual.

Com isso, o dado está certo do começo ao fim. Se o painel erra, o erro está na query.

## 4. A query

O `sql-review` revisou a query do painel, [department_headcount_salary.sql](../../pipelines/gold/db_employees/department_headcount_salary.sql). Ela pega o salário atual, mas **não filtra a lotação atual**:

```sql
JOIN employees.department_employee de ON de.department_id = d.id
JOIN employees.salary               s ON s.employee_id     = e.id
                                     AND s.to_date = '9999-01-01'
```

O revisor rodou a query como está e com o filtro que falta:

| departamento | no painel | lotação atual | a mais |
|---|---:|---:|---:|
| Development | 68.392 | 61.386 | 7.006 |
| Production | 58.706 | 53.304 | 5.402 |
| Sales | 42.000 | 37.701 | 4.299 |
| Marketing | 16.252 | 14.842 | 1.410 |
| Quality Management | 15.990 | 14.546 | 1.444 |
| Human Resources | 14.260 | 12.898 | 1.362 |
| Finance | 13.850 | 12.437 | 1.413 |
| **total** | **229.450** | **207.114** | **22.336** |

Os 22.336 a mais vêm de dois grupos:

- **13.349** pessoas que mudaram de departamento e são contadas no antigo e no atual;
- **8.987** pessoas que ainda recebem salário, mas cuja lotação já terminou. O painel as conta no departamento que deixaram.

O mais curioso estava no arquivo ao lado. Outra query, [department_salary_benchmark.sql](../../pipelines/gold/db_employees/department_salary_benchmark.sql), filtra a lotação atual e conta 207.114. A empresa tinha dois painéis que discordavam em 22 mil pessoas, e o certo era o menos visto.

A revisão também trouxe outros achados. O principal: uma query soma os salários de todos os períodos e chama isso de "total pago", mas o valor é o salário do período, não um pagamento.

## 5. O ouro herda o erro

A query do painel é a receita da tabela `gold.department_headcount_salary`, gravada no ouro a partir da prata. A prata está certa, mas a tabela sai com os mesmos 229.450.

O contrato do ouro dessa tabela, [department_headcount_salary.odcs.yaml](../../contracts/db_employees/gold/department_headcount_salary.odcs.yaml), tem uma regra que recalcula o headcount atual na prata e compara: `headcount_atual_por_departamento` **falha nos 7 departamentos**. As outras 22 regras do ouro passam. O contrato aponta a mesma culpada que o revisor: a receita.

## Confira você mesmo no DBeaver

Abra o arquivo `lake/lake.duckdb`. Cada camada é um schema (`bronze`, `silver`, `gold`), com uma view por tabela e o banco no nome (`db_employees_<tabela>`).

Lotados hoje (troque `silver` por `bronze` para ver que não muda): 207.114.

```sql
SELECT COUNT(DISTINCT employee_id)
FROM silver.db_employees_department_employee
WHERE to_date = DATE '9999-01-01';
```

O total do painel, no ouro: 229.450.

```sql
SELECT SUM(total_funcionarios)
FROM gold.db_employees_department_headcount_salary;
```

De onde vêm os 22.336 a mais: 13.349 mudaram de departamento e 8.987 estão sem lotação atual.

```sql
WITH sal AS (SELECT DISTINCT employee_id FROM silver.db_employees_salary
             WHERE to_date = DATE '9999-01-01'),
     cur AS (SELECT DISTINCT employee_id FROM silver.db_employees_department_employee
             WHERE to_date = DATE '9999-01-01')
SELECT COUNT(*) FILTER (WHERE de.employee_id IN (SELECT employee_id FROM cur))     AS mudou_de_depto,
       COUNT(*) FILTER (WHERE de.employee_id NOT IN (SELECT employee_id FROM cur)) AS lotacao_encerrada
FROM silver.db_employees_department_employee de
JOIN sal USING (employee_id)
WHERE de.to_date <> DATE '9999-01-01';
```

## O que ficou para o humano

Os agentes não corrigem nada sozinhos: o banco é só leitura e o contrato quem assina é o humano. Ficaram estas decisões:

1. **Aprovar a correção do painel**: uma linha, `AND de.to_date = '9999-01-01'`. Depois, rodar de novo a task da tabela no ouro.
2. **Definir o que é "funcionário ativo".** Com salário atual são 240.124; com lotação atual, 207.114. A diferença são 33.010 pessoas que recebem salário sem estar em nenhum departamento.
3. **Decidir os departamentos vazios** (d008, d009 e d010): dado que faltou ou departamento extinto?
4. **Decidir os três cadastros sem salário, cargo nem lotação** (ids 500000 a 500002): apagar ou excluir das análises.
5. **Confirmar o que é o valor do salário** (anual?) antes de calcular qualquer "total pago".

**Continua em** [Afinal, quantos funcionários a empresa tem?](historia-db_employees-2.md)
