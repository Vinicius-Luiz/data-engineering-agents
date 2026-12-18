# Conformidade: db_employees

Gerado pelo `contract-check`. Uma seção por camada, da origem ao ouro; cada uma é conferida contra o seu contrato e contra a camada anterior. Descartável: rodar o agente de novo reescreve este arquivo.

| camada | contrato | veredito |
|---|---|---|
| origem (banco) | [contract.odcs.yaml](../../contracts/db_employees/contract.odcs.yaml) | CUMPRE |
| bronze (`lake/bronze`) | o mesmo | CUMPRE |
| prata (`lake/silver`) | o mesmo | CUMPRE |
| ouro (`lake/gold`) | [contract-gold.odcs.yaml](../../contracts/db_employees/contract-gold.odcs.yaml) | NÃO CUMPRE |

## Origem · 2026-12-18 · contrato v0.2.0 (draft)
**Veredito: CUMPRE** · drift: 0 · regras: 17/17 passando

### Schema drift
Nenhum: 20 colunas, 5 chaves primárias e 4 relacionamentos conferem.

- Colunas (5 tabelas): tipo, nulidade e tamanho iguais ao contrato (SQL gerado por `tools/contract_compile.py`; resultado vazio).
- PKs, pelo catálogo (`pg_constraint`): `department (id)`, `department_employee (employee_id, department_id)`, `employee (id)`, `salary (employee_id, from_date)`, `title (employee_id, title, from_date)`; mesmas colunas e ordem.
- `department.dept_name unique: true`: garantido pelo índice único `idx_16979_dept_name` (não é constraint `UNIQUE`).
- FKs presentes: `department_employee.employee_id → employee.id`, `department_employee.department_id → department.id`, `salary.employee_id → employee.id`, `title.employee_id → employee.id`. Nenhuma FK nova entre tabelas do contrato.
- `employee.gender`: o tipo `employees.employee_gender` continua com os valores M e F. Não há CHECK constraints nas tabelas do contrato.

### Regras de qualidade
| regra | esperado | obtido | resultado |
|---|---|---|---|
| lotacao_vigente_unica | = 0 | 0 | ✅ |
| lotacao_periodo_valido | = 0 | 0 | ✅ |
| lotacao_sem_sobreposicao | = 0 | 0 | ✅ |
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

### O que fazer
- Nada a corrigir em relação ao contrato: o banco cumpre o que foi prometido. **Cumprir o contrato não garante que os painéis estejam certos**: o número inflado do headcount por departamento é defeito da query, não do dado (ver [review.md](review.md)).
- O contrato continua `draft`. Para promovê-lo a `active`, o humano preenche dono/time e SLA, confirma as colunas `restricted` (nome, sobrenome, nascimento, gênero, salário) e decide os PROBLEMAS CONHECIDOS de `description.limitations`, que não são regras e por isso ficam fora deste veredito. Remedidos hoje:
  - d008 (Logistic), d009 (Customers Relationship) e d010 (Architecture) sem nenhuma lotação; 29.923 funcionários sem lotação alguma; 33.010 dos 240.124 salários vigentes sem lotação vigente (24.023 sem lotação nenhuma, 8.987 com a última lotação encerrada). Afeta `department_headcount_salary.sql` e `department_salary_benchmark.sql`;
  - 3 funcionários (id 500000 a 500002, admitidos em 2024 e 2025) sem salário, cargo nem lotação.
- Lotações de duração zero (`from_date = to_date`): 47, das quais 13 começam no mesmo dia de outra lotação do mesmo funcionário (ex.: employee_id 91899, d005, 1999-12-19). Não são sobreposição (`lotacao_sem_sobreposicao` passa) e são registros válidos (decisão humana, no `usage` do contrato).

## Bronze · 2026-12-18 · contrato v0.1.0 (draft)
**Veredito: CUMPRE** · drift: 0 · regras: 21/21 passando · completude: 5/5 tabelas iguais à origem

Bronze em `lake/bronze/db_employees/`, carga de 2026-12-18 (`pipelines/bronze_load.py`), lida pelo `tools/db.ps1 -Engine duckdb` com o SQL de `tools/contract_compile.py --dialect duckdb --files`.

### Schema drift
Nenhum: 20 colunas em 5 tabelas conferem em nome e tipo (Parquet não guarda nulidade nem tamanho; a nulidade foi medida pelas regras `obrigatorias.<tabela>`, todas com 0 nulos). Chaves e FKs não existem em Parquet: a completude abaixo substitui essa parte.

### Regras de qualidade
Todas as regras portáveis passam na bronze, incluindo as `obrigatorias.<tabela>` (5). Nenhuma falha, então não há o que separar entre "só na bronze" e "herdado da origem".

### Completude (bronze × origem)
Origem contada em 2026-12-18: COUNT(*) no PostgreSQL. Bronze = `_lake.loads.rows` da carga mais recente.

| tabela | load_date | bronze | origem | resultado |
|---|---|---|---|---|
| employees.department | 2026-12-18 | 10 | 10 | conforme |
| employees.department_employee | 2026-12-18 | 286.897 | 286.897 | conforme |
| employees.employee | 2026-12-18 | 300.027 | 300.027 | conforme |
| employees.salary | 2026-12-18 | 2.844.047 | 2.844.047 | conforme |
| employees.title | 2026-12-18 | 443.308 | 443.308 | conforme |

Conferência extra (barata, no DuckDB): nenhuma PK do contrato repete na bronze, então contagens iguais não escondem duplicata compensando falta.

### O que fazer
- Nada na carga. Atualidade: todas as tabelas são da carga de hoje (2026-12-18); o contrato não tem SLA.
- "Cumpre" vale só para o que o contrato `draft` promete: os PROBLEMAS CONHECIDOS do `limitations` seguem com o humano.

## Prata · 2026-12-18 · contrato v0.1.0 (draft)
**Veredito: CUMPRE** · drift: 0 · regras: 21/21 passando · completude: 5/5 tabelas iguais à bronze

Prata em `lake/silver/db_employees/`, gerada por `pipelines/silver_transform.py` pelo padrão do lake (`docs/padrao-lake.md`) a partir da bronze de 2026-12-18; conferida com o contrato da origem (`--dialect duckdb --files`, `tools/db.ps1 -Engine duckdb -Layer silver`).

### Schema drift
Nenhum: 20 colunas em 5 tabelas conferem em nome e tipo com o contrato da origem (a limpeza não renomeia nem muda tipos; o fuso e os inteiros sem sinal mudam o tipo físico, não o lógico).

### Regras de qualidade
Todas as regras portáveis passam na prata, incluindo as `obrigatorias.<tabela>` (5). Nenhuma falha nova em relação à bronze.

### Completude (prata × bronze)
A prata nunca filtra linhas: comparação com `_lake.loads.rows` da bronze na mesma `load_date`.

| tabela | load_date | prata | bronze | resultado |
|---|---|---|---|---|
| employees.department | 2026-12-18 | 10 | 10 | conforme |
| employees.department_employee | 2026-12-18 | 286.897 | 286.897 | conforme |
| employees.employee | 2026-12-18 | 300.027 | 300.027 | conforme |
| employees.salary | 2026-12-18 | 2.844.047 | 2.844.047 | conforme |
| employees.title | 2026-12-18 | 443.308 | 443.308 | conforme |

### O que o padrão mudou (`info`)
Nada: nenhuma tabela tinha espaço sobrando, texto vazio, fuso ou inteiro sem sinal. A prata é idêntica à bronze.

### O que fazer
- Nada na transformação. Atualidade: todas as tabelas são da bronze de 2026-12-18.
- "Cumpre" vale só para o que o contrato `draft` promete: os PROBLEMAS CONHECIDOS do `limitations` seguem com o humano.

## Ouro · 2026-12-18 · contrato `db_employees-ouro` v0.1.0 (draft)
**Veredito: NÃO CUMPRE** · drift: 0 · regras: 22/23 passando · tabelas ausentes: 0

Ouro em `lake/gold/db_employees/`, gerado por `pipelines/gold_build.py` com as receitas **originais** de `pipelines/gold/db_employees/`, conferido com `contracts/db_employees/contract-gold.odcs.yaml` (`tools/db.ps1 -Engine duckdb -Layer gold`, que monta também a prata). As reconciliações são a promessa do cabeçalho de cada receita, medida contra a prata.

### Tabelas
| tabela | linhas | prata usada | consumidor |
|---|---|---|---|
| gold.active_engineers_headcount | 100 | `employees.employee`, `employees.title` | headcount de engenheiros ativos (RH) |
| gold.department_headcount_salary | 7 | `employees.department`, `employees.department_employee`, `employees.employee`, `employees.salary` | relatório de headcount por departamento (RH) |
| gold.department_salary_benchmark | 7 | `employees.department`, `employees.department_employee`, `employees.salary` | benchmark salarial por departamento (RH) |
| gold.employee_total_compensation | 20 | `employees.employee`, `employees.salary` | auditoria de compensação (RH) |
| gold.salary_full_extract | 2.844.047 | `employees.salary` | carga noturna do DW |
| gold.salary_trend_2000_2009 | 3 | `employees.salary` | modelo de projeção salarial (financeiro) |

### Reconciliação com a prata
| tabela | regra | medido | esperado | resultado |
|---|---|---|---|---|
| gold.active_engineers_headcount | `engenheiro_listado_esta_ativo`: Todo engenheiro listado tem o cargo vigente | 0 | = 0 | passa |
| gold.department_headcount_salary | `headcount_atual_por_departamento`: Headcount de cada departamento = lotações vigentes com salário vigente na prata | 7 | = 0 | **FALHA** |
| gold.department_salary_benchmark | `media_atual_por_departamento`: Média de cada departamento = média do salário vigente dos lotados na prata | 0 | = 0 | passa |
| gold.salary_full_extract | `extracao_completa`: Mesmo número de linhas da prata | 0 | = 0 | passa |
| gold.salary_trend_2000_2009 | `reajustes_por_ano`: Funcionários de cada ano = os da prata | 0 | = 0 | passa |

Grão, volume e `obrigatorias.<tabela>`: passam em todas as tabelas geradas.

### Onde nasceu e o que fazer
A prata cumpre o contrato da origem (seção anterior), então cada falha abaixo nasceu na **receita**. A correção é decisão humana: o `sql-review` já descreveu cada defeito e a correção sugerida em [review.md](review.md).

- `headcount_atual_por_departamento` (medido 7): ver `department_headcount_salary.sql:9` no review.
- Ressalvas herdadas, que o ouro não corrige (do `limitations`): Herdado da origem: d008, d009 e d010 sem lotações; salary.from_date termina em 2002-08-01; 3 cadastros de teste (ids 500000-500002). employee_total_compensation soma amount, que o contrato da origem diz não ser aditivo: não há reconciliação possível até o dono decidir o que é 'compensação total'.
