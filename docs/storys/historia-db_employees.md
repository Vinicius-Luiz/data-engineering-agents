# A empresa que tinha 22 mil funcionários a mais

*Uma história de uso real dos agentes no banco `db_employees` (PostgreSQL), contada em 2026-12-18. Todos os números saíram de consultas feitas nesse dia.*

## Prólogo

Todo mês o RH publica no dashboard de People Analytics o headcount e o salário médio por departamento. A tabela vem de uma query do time, hoje receita do ouro do lake: [department_headcount_salary.sql](../../pipelines/gold/db_employees/department_headcount_salary.sql).

Somando os sete departamentos do painel, a empresa tem **229.450** pessoas lotadas. Parece razoável, até alguém fazer outra conta: o banco tem **207.114** lotações vigentes. Alguém está contando 22 mil pessoas que não estão lá.

Os agentes foram chamados sem saber nada do banco, nem do painel. O roteiro foi o de sempre: conhecer o banco, ler a promessa, conferir o banco contra ela e só então revisar as queries.

## Capítulo 1: conhecer o banco

O `db-explore-schema` leu só o catálogo, sem varrer dados. Achou 11 tabelas, das quais cinco importam para o RH:

| tabela | linhas | chave primária |
|---|---|---|
| `employee` | 300.027 | `id` |
| `department` | 10 | `id` |
| `department_employee` | 286.897 | `(employee_id, department_id)` |
| `salary` | 2.844.047 (596 MB) | `(employee_id, from_date)` |
| `title` | 443.308 | `(employee_id, title, from_date)` |

As outras (séries de TV, estoque, cálculos) são tabelas de teste.

Duas coisas chamaram a atenção logo de cara:

- **Não existe "funcionário ativo" no cadastro.** `employee` não tem data de desligamento. Quem está na empresa só aparece pelas tabelas históricas, que guardam um registro por período `[from_date, to_date]`. O período vigente é o de `to_date = '9999-01-01'`.
- **A lotação é histórica.** A chave de `department_employee` é a dupla funcionário + departamento. Quem passou por dois departamentos tem duas linhas, e só uma delas é a vigente.

Quem conta "pessoas por departamento" nessa tabela e esquece o `to_date` conta todo mundo que já passou por lá.

## Capítulo 2: a promessa por escrito

O banco já tem um contrato de dados, [contract.odcs.yaml](../../contracts/db_employees/contract.odcs.yaml), ainda em `draft`. Para conferir se ele ainda descreve o banco, o `contract-generate` escreveu um rascunho do zero, num arquivo temporário (contrato é permanente e quem assina é o humano, então o agente não sobrescreve o que existe).

O rascunho bateu com o contrato existente: mesmas tabelas, tipos, chaves e relacionamentos, a mesma definição de vigente e as mesmas regras temporais (no máximo uma lotação, um salário e um cargo vigentes por pessoa; `from_date <= to_date`). E chegou aos mesmos **problemas conhecidos**, que o contrato registra em `limitations` porque as regras falharam nos dados:

- os departamentos d008 (Logistic), d009 (Customers Relationship) e d010 (Architecture) não têm nenhuma lotação;
- 29.923 funcionários não têm lotação alguma, e **33.010** dos 240.124 que têm salário vigente não têm lotação vigente;
- três cadastros (ids 500000, 500001 e 500002, admitidos em 2024 e 2025) não têm salário, cargo nem lotação.

Houve uma diferença: o contrato fala em 9 lotações de um dia só sobrepostas a outra do mesmo funcionário. Hoje são **13** (ex.: employee_id 91899, que entra em d004 e em d005 no mesmo dia, e sai de d005 no mesmo dia). É um detalhe, mas o número do contrato está velho e só o humano pode corrigi-lo. (A [segunda história](historia-db_employees-2.md) descobriu por quê: a regra dava 9 ou 13 conforme o desempate. Com a decisão do humano, o contrato v0.2.0 ganhou a regra `lotacao_sem_sobreposicao`, determinística, que passa com 0.)

A frase que importa para esta história está no `usage` do contrato: *para "atual" ou "ativo", filtre por `to_date = '9999-01-01'`*.

## Capítulo 3: o banco cumpre o que promete

O `contract-check` não usa IA para checar. O [tools/contract_compile.py](../../tools/contract_compile.py) transforma o contrato em SQL, e o agente só roda e interpreta. Resultado, na seção Origem do [check.md](../../reports/db_employees/check.md):

**CUMPRE** · drift 0 · 16 de 16 regras passando.

Nenhuma coluna mudou, as cinco chaves primárias e as quatro FKs estão lá, ninguém tem dois salários vigentes, nenhum período termina antes de começar.

Era a peça que faltava: **o dado está como o contrato promete. Se o painel está errado, o defeito está na query.**

## Capítulo 4: a query

O `sql-review` revisou as seis receitas de [pipelines/gold/db_employees/](../../pipelines/gold/db_employees/), com o schema real e o contrato na mão. A do painel é curta:

```sql
FROM employees.department          d
JOIN employees.department_employee de ON de.department_id = d.id
JOIN employees.employee             e ON e.id              = de.employee_id
JOIN employees.salary               s ON s.employee_id     = e.id
                                     AND s.to_date = '9999-01-01'
```

O salário está filtrado pelo vigente. A lotação, não. O `COUNT(DISTINCT e.id)` parece proteger contra duplicatas, mas só dentro de cada departamento: quem mudou de Development para Production é uma pessoa distinta nos dois.

O revisor mediu, no PostgreSQL, a query como está e a mesma query com `de.to_date = '9999-01-01'`:

| departamento | no painel | lotação vigente | a mais |
|---|---:|---:|---:|
| Development | 68.392 | 61.386 | 7.006 |
| Production | 58.706 | 53.304 | 5.402 |
| Sales | 42.000 | 37.701 | 4.299 |
| Marketing | 16.252 | 14.842 | 1.410 |
| Finance | 13.850 | 12.437 | 1.413 |
| Quality Management | 15.990 | 14.546 | 1.444 |
| Human Resources | 14.260 | 12.898 | 1.362 |
| **total** | **229.450** | **207.114** | **22.336** |

Os 22.336 a mais têm duas origens:

- **13.349 pessoas** que mudaram de departamento e aparecem no antigo e no atual;
- **8.987 pessoas** que ainda têm salário vigente, mas cuja única lotação já terminou: o painel as coloca no departamento que deixaram.

O salário médio também se mexe um pouco, porque o salário atual dessas pessoas entra na média do departamento antigo (Sales: 88.842,16 no painel, 88.852,97 com o filtro).

O erro não ficou só na query. A tabela `gold.department_headcount_salary`, carregada hoje no lake, soma os mesmos 229.450.

O mais curioso estava no arquivo ao lado. [department_salary_benchmark.sql](../../pipelines/gold/db_employees/department_salary_benchmark.sql), do time de Compensation & Benefits, filtra a lotação vigente e conta **207.114**. A empresa tinha dois painéis de departamento que discordavam em 22 mil pessoas, e o certo era o menos visto.

A revisão completa, em [review.md](../../reports/db_employees/review.md), traz mais quatro achados:

- **`employee_total_compensation.sql`** (erro): soma `amount` de todos os períodos e chama de "compensação total paga". O contrato diz que `amount` é o salário vigente no período (provável taxa anual), não um pagamento. Para o primeiro do ranking, a soma dá 2.553.036; ponderando pelos dias de cada período, 2.470.551.
- **`active_engineers_headcount.sql`** (aviso): promete "engenheiros ativos", mas não filtra o cargo vigente. São 227.881 cargos de engenharia de 150.888 pessoas, e 120.510 ativos. Hoje as 100 linhas que ela devolve são todas vigentes, por sorte da ordenação.
- **`salary_full_extract.sql`** (aviso): `SELECT *` em 596 MB toda noite.
- Um `LIKE '%Engineer%'` (informativo, barato nesta tabela).

## O que ficou para o humano

Os agentes não corrigem nada sozinhos: o banco é só leitura, a receita só muda com aprovação e o contrato só o humano assina. Ficaram estas decisões:

1. **Aprovar a correção da receita do painel**: uma linha, `AND de.to_date = '9999-01-01'` no join com `department_employee`. Depois disso, o `gold_build.py` recarrega o ouro.
2. **Decidir o que é "funcionário ativo".** Pelo salário vigente são 240.124; pela lotação vigente, 207.114. A diferença são os 33.010 com salário e sem lotação, que nenhum dos dois painéis mostra. Isso pede uma definição de negócio, não um ajuste de SQL.
3. **Decidir os departamentos vazios** (d008, d009, d010): dado que faltou na carga ou departamentos que não existem mais?
4. **Decidir os três cadastros de teste** (ids 500000 a 500002): apagar na origem ou só excluir das análises.
5. **Confirmar o significado de `salary.amount`** (taxa anual?) antes de qualquer número de "total pago".
6. ~~Atualizar o número das lotações de um dia~~ (feito no contrato v0.2.0). Preencher dono e SLA, se quiser promovê-lo a `active`.

## Bastidores: como esta história foi produzida

- **Skills usadas:** `db-connect` e `db-explore-schema` (catálogo), `contract-generate` (rascunho num arquivo temporário, validado no `check-jsonschema` e comparado com o contrato existente), `contract-check` (SQL do `contract_compile.py`, rodado na origem) e `sql-review` (`tools/sql_rules.py`, `EXPLAIN` das receitas no DuckDB e no PostgreSQL, e consultas de confirmação).
- **Só leitura:** toda consulta passou por `tools/db.ps1`, com um usuário sem privilégio de escrita.
- **Números conferidos duas vezes:** o total do painel (229.450) e o das lotações vigentes (207.114) foram medidos por dois caminhos: a própria query e uma contagem independente. Os 33.010 e os 22.336 também foram decompostos e somados de volta.
- **Produtos:** [review.md](../../reports/db_employees/review.md), seção Origem de [check.md](../../reports/db_employees/check.md) e o contrato [contract.odcs.yaml](../../contracts/db_employees/contract.odcs.yaml), que não foi alterado.

**Continua em** [Afinal, quantos funcionários a empresa tem?](historia-db_employees-2.md)
