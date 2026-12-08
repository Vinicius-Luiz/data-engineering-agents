# Perguntas respondidas pelo analista: db_employees

Contrato `db_employees-rh` v0.1.0 está em **draft**: as definições abaixo ainda não foram assinadas por um humano.

## 1. Quantos funcionários a empresa tem hoje?
**Resposta: 240.124 funcionários** · contrato v0.1.0 (draft) · 2026-12-08

**Como o contrato leu a pergunta:** "hoje" → registro vigente, `to_date = '9999-01-01'` (description.usage); `employee` não tem data de desligamento, "ativo" só se deduz pelas tabelas históricas (description de employee).
**Suposições:**
- funcionário de hoje = quem tem salário vigente (`salary.to_date = '9999-01-01'`); o contrato não diz qual tabela histórica define "ativo". `title` vigente dá o mesmo número (240.124); `department_employee` vigente dá 207.114 (ver ressalva de lotação).

```sql
SELECT COUNT(*) AS funcionarios_com_salario_vigente, COUNT(DISTINCT employee_id) AS distintos
FROM employees.salary
WHERE to_date = '9999-01-01';
```

**Prova:** `COUNT(*)` = `COUNT(DISTINCT employee_id)` = 240.124; cargo vigente = 240.124 (bate). Cadastro total = 300.027 (inclui desligados; não é "hoje").
**Ressalvas:** problema conhecido (3): 3 funcionários (id 500000 a 500002, admitidos em 2024/2025) não têm salário, cargo nem lotação; se forem ativos, o número sobe para 240.127. O contrato não diz se são dado faltando ou cadastro inválido.

## 2. Qual o headcount por departamento?
**Resposta: 207.114 pessoas lotadas hoje, distribuídas abaixo** · contrato v0.1.0 (draft) · 2026-12-08

| id | departamento | headcount |
|---|---|---|
| d001 | Marketing | 14.842 |
| d002 | Finance | 12.437 |
| d003 | Human Resources | 12.898 |
| d004 | Production | 53.304 |
| d005 | Development | 61.386 |
| d006 | Quality Management | 14.546 |
| d007 | Sales | 37.701 |
| d008 | Logistic | 0 |
| d009 | Customers Relationship | 0 |
| d010 | Architecture | 0 |

**Como o contrato leu a pergunta:** "headcount" → lotação vigente, `department_employee.to_date = '9999-01-01'` (description.usage, description da tabela); recorte → `department_employee` (um registro por funcionário e departamento) ligada a `department.id` (relationships).
**Suposições:** nenhuma.

```sql
SELECT d.id, d.dept_name, COUNT(de.employee_id) AS headcount
FROM employees.department d
LEFT JOIN employees.department_employee de
  ON de.department_id = d.id AND de.to_date = '9999-01-01'
GROUP BY d.id, d.dept_name
ORDER BY d.id;
```

**Prova:** soma dos grupos = 207.114 = `COUNT(*)` = `COUNT(DISTINCT employee_id)` das lotações vigentes (regra `lotacao_vigente_unica`: ninguém conta em dois departamentos).
**Ressalvas:** problema conhecido (1): d008, d009 e d010 não têm nenhuma lotação (aparecem com 0); **33.010 funcionários com salário vigente (de 240.124) não têm lotação vigente** e ficam fora do headcount por departamento. Problema (2) (9 lotações sobrepostas com from_date = to_date) não afeta a contagem vigente.

## 3. Qual o salário médio atual em Sales?
**Resposta: 88.852,97 (unidade monetária do banco, provável taxa anual)** sobre 37.701 pessoas · contrato v0.1.0 (draft) · 2026-12-08

**Como o contrato leu a pergunta:** "atual" → `to_date = '9999-01-01'` em **salary e department_employee** (description.usage); "salário" → `salary.amount`, valor vigente no período, provável taxa anual, média é válida (não é soma entre períodos); "Sales" → `department.dept_name = 'Sales'` (d007).
**Suposições:**
- amount é salário anual (o contrato diz "a confirmar pelo humano"); a moeda não é definida.

```sql
SELECT COUNT(*) AS pessoas, ROUND(AVG(s.amount), 2) AS salario_medio
FROM employees.salary s
JOIN employees.department_employee de
  ON de.employee_id = s.employee_id AND de.to_date = '9999-01-01'
JOIN employees.department d ON d.id = de.department_id
WHERE s.to_date = '9999-01-01'
  AND d.dept_name = 'Sales';
```

**Prova:** consulta por `IN` (sem join) dá 37.701 funcionários distintos (= linhas do join, sem multiplicação) e média 88.852,97; mínimo 39.426 e máximo 158.220, dentro da faixa do contrato (38.623 a 158.220).
**Ressalvas:** problema conhecido (1): 33.010 pessoas com salário vigente não têm lotação vigente; se alguma for de Sales, está fora da média (tamanho desconhecido).

## 4. Quantos engenheiros ativos nós temos?
**Resposta: 120.510 engenheiros ativos (família Engineer); 30.983 se "engenheiro" for só o cargo `Engineer`** · contrato v0.1.0 (draft) · 2026-12-08

**Como o contrato leu a pergunta:** "ativo" → cargo vigente, `title.to_date = '9999-01-01'` (description de title); "engenheiro" → cargos observados no contrato: Assistant Engineer, Engineer, Senior Engineer (description de title).
**Suposições:**
- "engenheiro" = os três cargos com "Engineer" no nome; Technique Leader não entra. O contrato não define a família de cargos.

```sql
SELECT t.title, COUNT(*) AS pessoas
FROM employees.title t
WHERE t.to_date = '9999-01-01'
  AND t.title IN ('Engineer', 'Senior Engineer', 'Assistant Engineer')
GROUP BY t.title
ORDER BY t.title;
-- Assistant Engineer 3.588 · Engineer 30.983 · Senior Engineer 85.939
```

Duas leituras: **120.510** responde "quantas pessoas têm cargo de engenharia hoje"; **30.983** responde "quantas têm exatamente o cargo Engineer".
**Prova:** 3.588 + 30.983 + 85.939 = 120.510 = `COUNT(DISTINCT employee_id)`; todas as 120.510 têm também salário vigente (consistente com "ativo").
**Ressalvas:** nenhuma que toque a resposta (os 3 cadastros incompletos não têm cargo).

## 5. Quanto o funcionário 10001 recebeu ao longo da carreira?
**Resposta: o contrato não permite responder assim**

**Motivo:** `salary.amount` é "Valor do salário vigente no período (provável taxa anual; não é valor pago). Não aditivo entre períodos." e a descrição da tabela diz "Somar amount entre períodos não dá o total pago". O banco não registra pagamentos.
**O que falta decidir:** confirmar a semântica de `amount` (taxa anual?) e se "recebido" pode ser estimado como taxa × duração do período (pro rata). Quem decide: o dono do contrato (ainda não definido; contrato em draft).
**Alternativa que o contrato permite:** o histórico do funcionário 10001: 17 períodos salariais de 1986-06-26 até hoje, salário vigente de 88.958 (provável taxa anual).

```sql
SELECT COUNT(*) AS periodos, MIN(from_date) AS inicio, MAX(to_date) AS fim,
       MAX(amount) FILTER (WHERE to_date = '9999-01-01') AS salario_vigente
FROM employees.salary
WHERE employee_id = 10001;
```

## 6. Quantos funcionários foram desligados em 2001?
**Resposta: 7.241 funcionários** · contrato v0.1.0 (draft) · 2026-12-08

**Como o contrato leu a pergunta:** "desligado" → **não definido**: `employee` "Não tem data de desligamento"; vigência = `to_date = '9999-01-01'` (description.usage).
**Suposições:**
- desligado = funcionário sem salário vigente; data do desligamento = o maior `to_date` do seu histórico salarial. O contrato não define desligamento.
- "em 2001" = esse último `to_date` entre 2001-01-01 e 2001-12-31.

```sql
SELECT COUNT(*) AS desligados_2001
FROM (
  SELECT employee_id, MAX(to_date) AS ultimo_fim
  FROM employees.salary
  GROUP BY employee_id
) u
WHERE u.ultimo_fim >= DATE '2001-01-01' AND u.ultimo_fim < DATE '2002-01-01';
```

**Prova:** a mesma conta pelo histórico de cargos (`title`) dá 7.241 (bate). No total, 59.900 funcionários não têm salário vigente (+ 240.124 vigentes = 300.024 com histórico).
**Ressalvas:** dados de salário vão até from_date 2002-08-01; "desligamento" aqui é inferido do fim do último período, não é um evento registrado. Pode incluir ex-funcionários e não distingue demissão de pedido de saída ("demitido" ≠ "desligado": o banco não tem o motivo).

## 7. Quantos episódios de The Office existem no banco?
**Resposta: o contrato não permite responder assim**

**Motivo:** `the_office` e `the_office_season` estão explicitamente **fora do contrato** (description.limitations: "tabelas de teste"). Este agente só responde sobre tabelas do contrato; nenhuma consulta foi feita.
**O que falta decidir:** se essas tabelas devem ter contrato (e dono). Quem decide: o humano dono dos dados.
**Alternativa:** nenhuma dentro deste contrato; seria preciso gerar um contrato para elas (`contract-generate`).
