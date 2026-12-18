# Respostas: db_employees

Perguntas respondidas pelo [contrato](../../contracts/db_employees/contract.odcs.yaml) v0.1.0, que está em `draft`: as definições ainda não foram assinadas por um humano. Antes de usar o ouro, as regras do [contrato do ouro](../../contracts/db_employees/contract-gold.odcs.yaml) rodaram hoje (`tools/contract_compile.py --dialect duckdb --files`): 22 de 23 passam; falha `headcount_atual_por_departamento` (7 de 7 departamentos), então `gold.department_headcount_salary` não é usada. `gold.department_salary_benchmark` passa em todas.

## Quantos funcionários a empresa tem hoje?
**Resposta: 240.124 funcionários** · fonte: prata (load_date 2026-12-18) · contrato v0.1.0 (draft) · 2026-12-18

**Como o contrato leu a pergunta:** "hoje" → registro vigente, `to_date = '9999-01-01'` (`description.usage`); "funcionário ativo" → `employee` não tem data de desligamento, o ativo "só se deduz pelas tabelas históricas" (`description` de `employee`); entre as históricas, `salary` e `title` têm 240.124 vigentes e `department_employee` 207.114, então vale a mais completa, `salary`.
**Suposições:** funcionário de hoje = quem tem salário vigente.

Nenhuma tabela do ouro responde: as duas que contam pessoas contam só quem tem lotação (outra população). A consulta lê a prata porque `salary` tem 2,8 milhões de linhas e 596 MB, acima do limite de custo para a origem.

```sql
SELECT COUNT(*) AS funcionarios_hoje, COUNT(DISTINCT employee_id) AS ids_distintos
FROM employees.salary
WHERE to_date = DATE '9999-01-01';
-- 240124 | 240124
```

**Prova:** `COUNT(*)` = `COUNT(DISTINCT employee_id)` = 240.124. Na prata, 240.124 têm cargo vigente e os dois conjuntos coincidem (o `JOIN` salário × cargo vigentes dá 240.124). Na origem (PostgreSQL), salário vigente e cargo vigente dão os mesmos 240.124.
**Ressalvas:**
- O cadastro tem 300.027 linhas: 59.903 a mais que a resposta. São quem não tem salário vigente (provavelmente desligados; o contrato não define desligamento) e, entre eles, os 3 cadastros de teste (ids 500000-500002), sem salário, cargo nem lotação (problema conhecido 3).
- 33.010 dos 240.124 não têm lotação vigente (problema conhecido 1): por isso a soma por departamento dá 207.114.

## Quantos funcionários há por departamento hoje?
**Resposta: Development 61.386 · Production 53.304 · Sales 37.701 · Marketing 14.842 · Quality Management 14.546 · Human Resources 12.898 · Finance 12.437 (total 207.114); Logistic, Customers Relationship e Architecture: 0** · fonte: ouro `gold.department_salary_benchmark` (load_date 2026-12-18) · contrato v0.1.0 (draft) · 2026-12-18

**Como o contrato leu a pergunta:** "hoje" → `to_date = '9999-01-01'` em **cada** tabela histórica (`description.usage`); "por departamento" → `department_employee`, um registro por funcionário e departamento (`dataGranularityDescription`); no ouro, `total_funcionarios` = "Funcionários com lotação e salário vigentes" (mesma definição).
**Suposições:** nenhuma.

`gold.department_headcount_salary` tem a mesma medida no nome, mas a regra dela falha: a receita não filtra a lotação vigente e conta quem já saiu do departamento (Sales 42.000; soma 229.450).

```sql
SELECT departamento, total_funcionarios
FROM gold.department_salary_benchmark
ORDER BY total_funcionarios DESC;
```

**Prova:** refeito na prata com uma consulta própria (os 10 departamentos, lotação vigente com `LEFT JOIN` no salário vigente): os mesmos 7 números, d008-d010 com 0, e todo lotado vigente tem salário vigente. A soma dos 7 (207.114) é igual ao total de lotações vigentes, e a regra `lotacao_vigente_unica` garante uma por pessoa.
**Ressalvas:**
- A soma por departamento (207.114) não é o total de funcionários (240.124): 33.010 ativos não têm lotação vigente. 24.023 nunca tiveram lotação e 8.987 tiveram uma que terminou (problema conhecido 1; ver a [triagem](triage.md)).
- Logistic, Customers Relationship e Architecture aparecem com 0 porque não têm nenhuma linha de lotação, não porque estão vazios de verdade (problema conhecido 1).

## Qual o salário médio atual em Sales?
**Resposta: 88.852,97 (média do `amount` vigente de 37.701 pessoas lotadas em Sales)** · fonte: ouro `gold.department_salary_benchmark` (load_date 2026-12-18) · contrato v0.1.0 (draft) · 2026-12-18

**Como o contrato leu a pergunta:** "salário" → `salary.amount`, valor do salário vigente no período, provável taxa anual (a confirmar pelo humano), não aditivo entre períodos, e média não é soma (`description` de `amount`); "atual" → `to_date = '9999-01-01'` no salário **e** na lotação; "em Sales" → `department.dept_name = 'Sales'` (d007). No ouro, `salario_medio` = "Média do salário vigente" de quem tem lotação e salário vigentes, com a regra `media_atual_por_departamento` passando.
**Suposições:** nenhuma.

```sql
SELECT departamento, total_funcionarios, salario_medio, mediana, salario_minimo, salario_maximo
FROM gold.department_salary_benchmark
WHERE departamento = 'Sales';
-- Sales | 37701 | 88852.97 | 88516.0 | 39426 | 158220
```

**Prova:** refeito na prata (lotação vigente em Sales `JOIN` salário vigente): 37.701 pessoas, média 88.852,97, mínimo 39.426 e máximo 158.220, dentro da faixa que o contrato descreve (38.623 a 158.220). O outro número do ouro, 88.842,16 de `gold.department_headcount_salary`, mistura quem já saiu de Sales e a regra daquela tabela falha.
**Ressalvas:**
- Unidade: o contrato diz "provável taxa anual", ainda não confirmada.
- Fica de fora quem está ativo e sem lotação vigente (33.010 pessoas, média 67.579,06): se parte delas é de Sales, a média muda, e os dados não dizem quanto (problema conhecido 1).
