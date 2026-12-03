# Conformidade: db_employees · 2026-12-03 · contrato v0.1.0 (draft)
**Veredito: CUMPRE** · drift: 0 · regras: 16/16 passando

## Schema drift
Nenhum: 20 colunas, 5 chaves primárias e 4 relacionamentos conferem.

- Colunas (5 tabelas): tipo lógico, nulidade e tamanho iguais ao contrato (consulta gerada por `tools/contract_compile.py`, resultado vazio).
- PKs: `department (id)`, `department_employee (employee_id, department_id)`, `employee (id)`, `salary (employee_id, from_date)`, `title (employee_id, title, from_date)`, mesmas colunas e ordem.
- `department.dept_name unique: true`: garantido pelo índice único `idx_16979_dept_name` (não é constraint `UNIQUE`, por isso não aparece na consulta de `pg_constraint`).
- FKs declaradas presentes: `department_employee.employee_id → employee.id`, `department_employee.department_id → department.id`, `salary.employee_id → employee.id`, `title.employee_id → employee.id`. Nenhuma FK nova entre tabelas do contrato.
- `employee.gender` enum (M, F): o tipo `employees.employee_gender` continua com os mesmos valores. Não há CHECK constraints no contrato.

## Regras de qualidade
| regra | esperado | obtido | resultado |
|---|---|---|---|
| lotacao_vigente_unica | = 0 | 0 | ✅ |
| lotacao_periodo_valido | = 0 | 0 | ✅ |
| lotacao_volume | > 0 | 286.897 | ✅ |
| admissao_apos_nascimento | = 0 | 0 | ✅ |
| funcionario_volume | > 0 | 300.027 | ✅ |
| salario_vigente_unico | = 0 | 0 | ✅ |
| salario_periodo_valido | = 0 | 0 | ✅ |
| salario_sem_sobreposicao | = 0 | 0 | ✅ |
| salario_apos_admissao | = 0 | 0 | ✅ |
| salario_volume | > 0 | 2.844.047 | ✅ |
| salario_positivo | = 0 | 0 | ✅ |
| cargo_vigente_unico | = 0 | 0 | ✅ |
| cargo_periodo_valido | = 0 | 0 | ✅ |
| cargo_sem_sobreposicao | = 0 | 0 | ✅ |
| cargo_volume | > 0 | 443.308 | ✅ |
| cargo_to_date_sem_nulos | = 0 | 0 | ✅ |

## O que fazer
- Nada a corrigir em relação ao contrato. Ele continua `draft`: para promover a `active`, o humano precisa preencher dono/time e SLA, confirmar as colunas `restricted` (nome, sobrenome, nascimento, gênero, salário) e decidir os PROBLEMAS CONHECIDOS de `description.limitations`, que não são regras e por isso não entram neste veredito:
  - d008, d009 e d010 sem nenhuma lotação; 33.010 funcionários com salário vigente sem lotação vigente (afeta `department_headcount_salary.sql` e `department_salary_benchmark.sql`);
  - 9 sobreposições de período em `department_employee`;
  - 3 funcionários (500000 a 500002) sem salário, cargo nem lotação.
