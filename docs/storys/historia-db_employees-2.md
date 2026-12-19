# Afinal, quantos funcionários a empresa tem?

*Continuação de [O contrato do db_employees](historia-db_employees.md). Os números foram conferidos no PostgreSQL local e nas três camadas do lake (bronze, prata e ouro, carga de 2026-12-18).*

## Quatro respostas para uma pergunta

A diretoria perguntou: **quantos funcionários nós temos hoje?**

Em dez minutos havia quatro números, todos do mesmo banco `db_employees`:

| Quem respondeu | Número |
|---|---|
| Quem contou o cadastro | 300.027 |
| O dashboard de People Analytics | 229.450 |
| O benchmark de salários | 207.114 |
| Ninguém ainda | 240.124 |

Ninguém inventou nada: cada número conta uma coisa, e ninguém sabia qual.

O banco já tinha um [contrato](../../contracts/db_employees/contract.odcs.yaml), que diz o que cada dado significa. Entraram em cena o **analista** (`contract-ask`), que responde pelo contrato, e a **triagem** (`contract-triage`), que explica falhas.

## O analista responde

Antes de escrever SQL, o analista leu o contrato:

- "hoje" é o registro vigente (data de fim `9999-01-01`);
- sem data de desligamento no cadastro, "ativo" é quem tem salário vigente (o cargo vigente dá as mesmas pessoas; a lotação, menos).

### De que camada vem cada resposta

No lake, a **bronze** é a cópia da origem, a **prata** é a bronze limpa e o **ouro** tem as tabelas prontas, feitas pelas queries do time. O analista prefere o ouro, mas antes roda as regras do [contrato do ouro](../../contracts/db_employees/contract-gold.odcs.yaml):

| Tabela do ouro | Regras | O analista |
|---|---|---|
| `department_headcount_salary` (dashboard) | **falha** em 7 de 7 departamentos | recusou |
| `department_salary_benchmark` (benchmark) | passa | usou |

Nenhuma tabela do ouro conta a empresa toda: o benchmark só conta quem tem departamento. O total veio da **prata**.

**Resposta: 240.124 funcionários.**

Agora os quatro números se explicam:

| Número | O que conta | Onde o analista conferiu |
|---|---|---|
| 300.027 | todo mundo já cadastrado, inclusive quem saiu e os 3 testes | prata |
| **240.124** | **quem está ativo hoje** | **prata** |
| 229.450 | soma, por departamento, quem já passou por ele | ouro (recusado) |
| 207.114 | ativos com departamento: faltam 24.023 + 8.987 = 33.010 | ouro (benchmark) |

### Por departamento

Veio do benchmark, no ouro: Development lidera com 61.386, Finance fecha com 12.437. A soma dá 207.114, não 240.124, e a resposta veio com esse aviso.

### Salário médio em Sales

**88.852,97**, das 37.701 pessoas lotadas hoje em Sales (benchmark, no ouro). O analista refez a conta na prata e chegou ao mesmo valor. O dashboard mostrava 42.000 pessoas, porque contava quem já saiu de Sales.

O contrato não confirma se o valor é anual, e os ativos sem departamento podem mudar a média.


## A triagem: o que estava errado

A triagem contou cada problema na origem, na bronze e na prata. Se ele nascesse numa camada, o culpado seria o job dela. Não foi o caso: todos os números abaixo são iguais nas três, então tudo vem da origem.

### Departamentos sem ninguém

Três departamentos (Logistic, Customers Relationship e Architecture) não têm nenhuma lotação. Nem histórica.

Ao mesmo tempo, 24.023 ativos nunca tiveram departamento, cerca de 10% dos admitidos em todo ano, e nenhum é engenheiro. Os três departamentos também não têm gerentes.

Provavelmente a carga da origem perdeu um bloco. Veredito: **dado**, confiança média.

### Ativos com a lotação encerrada

Outros 8.987 ativos tiveram departamento, mas a última lotação acabou sem outra começar. O perfil é outro: muitos engenheiros, fins espalhados como transferências normais.

Dado faltando, ou o RH aceita ativo sem departamento? Os dados não dizem. Veredito: **indefinido**, pergunta para o RH.

### A regra que dava 0, 9 ou 13

O contrato dizia que 9 lotações se sobrepunham no tempo. A triagem não achou nenhuma sobreposição de verdade.

Existem 47 lotações de um dia só; em 13, outra lotação da mesma pessoa começa no mesmo dia. A regra ordenava só pela data de início. No empate, a ordem fica a critério do banco, e o resultado muda:

| Desempate | Origem | Bronze | Prata |
|---|---|---|---|
| nenhum (regra original) | 9 | 9 | 8, 9 ou 10 |
| data de fim, crescente | 0 | 0 | 0 |
| data de fim, decrescente | 13 | 13 | 13 |

Na prata, o mesmo dado deu um número diferente a cada execução. Uma regra assim não pode reprovar dado nenhum. Veredito: **regra**, confiança alta.

### Três cadastros de teste

Os ids 500000, 500001 e 500002 foram admitidos em 2024 e 2025; o resto da base foi admitido até 2000. Os três não têm salário, cargo nem lotação.

Veredito: **dado**, com cara de teste. A triagem deixou um script de remoção comentado para o humano; o agente não altera o banco.


## O desfecho da regra

O dono do contrato reescreveu a regra: agora ela desempata pela data de fim e passa com 0 nas três camadas. O humano também decidiu que lotação de um dia é registro válido. O contrato foi para a versão 0.2.0.

## Confira você mesmo no DBeaver

O `lake/gold.duckdb` tem uma view por tabela de cada camada, nos schemas `db_employees_bronze`, `db_employees_silver` e `db_employees_gold`.

Na prata (troque por `bronze` e nada muda): 300.027, 240.124 e 207.114.

```sql
SELECT
 (SELECT COUNT(*) FROM db_employees_silver.employee) AS cadastro,
 (SELECT COUNT(DISTINCT employee_id) FROM db_employees_silver.salary WHERE to_date = '9999-01-01') AS ativos,
 (SELECT COUNT(DISTINCT employee_id) FROM db_employees_silver.department_employee WHERE to_date = '9999-01-01') AS lotados_hoje;
```

No ouro, dashboard e benchmark: 229.450 e 207.114.

```sql
SELECT 'dashboard' AS tabela, SUM(total_funcionarios) AS soma FROM db_employees_gold.department_headcount_salary
UNION ALL
SELECT 'benchmark', SUM(total_funcionarios) FROM db_employees_gold.department_salary_benchmark;
```

## O que ficou para o humano

- [ ] **Time da carga:** recarregar na origem as lotações e os gerentes dos três departamentos vazios. O lake se refaz depois.
- [ ] **RH:** dizer se alguém ativo pode ficar sem departamento (os 8.987).
- [ ] **Dono do cadastro:** confirmar que os ids 500000-500002 são teste e decidir sobre o script.
- [ ] **People Analytics:** corrigir a receita do dashboard, com revisão de SQL e aprovação humana.
- [ ] **Todos:** confirmar o dono do contrato. Ele já está `active`, mas dono e SLA seguem sem confirmação.
- [x] **Dono do contrato:** regra de sobreposição reescrita e lotação de um dia aceita (v0.2.0).
