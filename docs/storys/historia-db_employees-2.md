# Afinal, quantos funcionários a empresa tem?

*Continuação de [O contrato do db_employees](historia-db_employees.md). Todos os números abaixo saíram de consultas rodadas em 2026-12-18 no PostgreSQL local e no lake (prata e ouro), cada um conferido em duas fontes.*

## Prólogo

A diretoria fez a pergunta mais simples possível: **quantos funcionários nós temos hoje?**

Em dez minutos havia quatro respostas na mesa, todas tiradas do mesmo banco `db_employees`:

| Quem respondeu | Número | De onde veio |
|---|---|---|
| Quem contou o cadastro | **300.027** | `SELECT COUNT(*)` de `employees.employee` |
| O dashboard de People Analytics | **229.450** | soma da coluna `total_funcionarios` de `gold.department_headcount_salary` |
| O benchmark de Compensation & Benefits | **207.114** | soma de `gold.department_salary_benchmark` |
| ? | **240.124** | ninguém ainda |

Ninguém estava inventando. Cada número conta uma coisa diferente. O problema é que ninguém sabia qual coisa.

O banco já tinha um [contrato](../../contracts/db_employees/contract.odcs.yaml), ainda em rascunho (`draft`), escrito na história anterior. No fim dele, em `limitations`, havia uma lista de **problemas conhecidos** esperando decisão. Dois agentes entraram em cena: a **triagem de falhas** (`contract-triage`), para entender esses problemas, e o **analista** (`contract-ask`), para responder a pergunta.

## Capítulo 1: o que o contrato já sabia

O contrato listava três problemas encontrados quando foi gerado:

1. três departamentos sem nenhuma lotação, e dezenas de milhares de pessoas sem departamento;
2. lotações que se sobrepõem no tempo;
3. três cadastros sem salário, cargo nem lotação.

E terminava com uma pergunta para o humano: *cada problema é do dado (corrigir a carga) ou da regra (descartar)?* Ninguém tinha respondido. A triagem existe para entregar essa resposta pronta para decidir.

## Capítulo 2: os departamentos fantasmas

A primeira consulta da triagem contou as lotações por departamento. Sete deles têm milhares de linhas. **Logistic (d008), Customers Relationship (d009) e Architecture (d010) têm zero.** Não é que estejam vazios: não existe nenhuma linha deles, nem histórica.

Do outro lado, 29.923 funcionários nunca tiveram lotação. Três são os cadastros de teste do Capítulo 5. Os outros 29.920 têm salário e cargo, e 24.023 deles estão ativos hoje.

A triagem procurou o padrão:

- **No tempo:** os sem lotação são cerca de 10% dos admitidos em **todo** ano de 1985 a 1999 (entre 9,7% e 10,7%). Nada de pico, nada de degrau.
- **No perfil:** os 24.023 ativos são todos Senior Staff (18.286), Staff (5.735) ou Manager (2). Nenhum engenheiro. Os lotados têm os sete cargos.
- **Na consulta cruzada:** a tabela de gerentes também não tem nenhuma linha de d008, d009 ou d010.

Um pedaço fixo da empresa, com perfil próprio, sumindo de todas as tabelas que dependem do departamento: a assinatura de uma **carga que perdeu um bloco**. Veredito: **DADO, confiança média**. Média porque nenhuma coluna liga essas pessoas a d008-d010; a ligação é provável, não provada.

## Capítulo 3: os 8.987 que ninguém explica

O contrato dizia que 33.010 pessoas com salário vigente não têm lotação vigente. A triagem abriu esse número e achou dois grupos:

- **24.023** que nunca tiveram lotação (o bloco do Capítulo 2);
- **8.987** que tiveram, mas a última terminou e nenhuma nova começou, enquanto salário e cargo continuam valendo.

O segundo grupo não se parece com o primeiro. Tem engenheiros (4.040 Senior Engineers, 1.457 Engineers), e o fim das lotações cresce devagar ano a ano até 2002, como uma série normal de transferências. Pode ser gente transferida para um departamento cujas linhas faltam. Pode ser que o RH aceite alguém ativo sem departamento. Os dados não separam as duas leituras.

A triagem não chutou: marcou **INDEFINIDO** e deixou uma pergunta objetiva para o RH, com o que cada resposta implica.

## Capítulo 4: a regra que dava 0, 9 ou 13

O segundo problema conhecido falava em "9 linhas sobrepostas". A triagem foi contar e não achou nenhuma sobreposição de verdade: nenhum par de lotações do mesmo funcionário se cruza no tempo.

O que existe são 47 lotações de **dia único** (começam e terminam no mesmo dia). Em 13 delas, outra lotação da mesma pessoa começa no mesmo dia.

E o "9"? A regra usava `LAG` ordenado só por `from_date`. Quando duas lotações começam no mesmo dia, a ordem entre elas é sorteio do banco. A triagem rodou a mesma regra três vezes:

| Desempate | Violações |
|---|---|
| nenhum (como no contrato) | 9 |
| `to_date` crescente | 0 |
| `to_date` decrescente | 13 |

Uma regra que muda de resposta conforme o desempate não pode reprovar dado nenhum. Veredito: **REGRA, confiança alta**. Antes de julgar as 13 linhas, o dono do contrato precisa reescrever a regra e decidir se lotação de dia único vale. Impacto: só o dashboard lê essas linhas, e pode contar até 9 pessoas num departamento a mais. É desprezível.

## Capítulo 5: os três cadastros de 2024

Três funcionários, ids 500000, 500001 e 500002, foram admitidos em 2024 e 2025. O resto da base termina em 2002-08-01, e a última admissão real é de 2000-01-28. Os três vêm logo depois do maior id (499.999) e não têm nenhuma linha de salário, cargo ou lotação.

Veredito: **DADO, confiança alta**, com cara de cadastro de teste. Nenhuma tabela do ouro é afetada (todas as receitas cruzam com salário ou cargo). Mas quem conta o cadastro direto leva os três junto. A triagem deixou um script de remoção **comentado** para o humano revisar e rodar. O agente não executa nada no banco.

Os quatro vereditos estão na [triagem](../../reports/db_employees/triage.md).

## Capítulo 6: o analista responde

Com os problemas entendidos, o analista pegou a pergunta. Antes de qualquer SQL, ele leu o que o contrato diz sobre cada palavra:

- **"hoje"**: o registro vigente, `to_date = '9999-01-01'`;
- **"funcionário ativo"**: o cadastro não tem data de desligamento; o ativo "só se deduz pelas tabelas históricas";
- das três históricas, salário e cargo têm 240.124 vigentes e lotação tem 207.114. Vale a mais completa.

**Resposta: 240.124 funcionários.** A prova independente: as mesmas 240.124 pessoas têm salário vigente e cargo vigente, na prata e na origem.

Agora os quatro números da mesa se explicam:

| Número | O que ele conta de verdade |
|---|---|
| 300.027 | todo mundo que já foi cadastrado: inclui 59.900 sem salário vigente (provavelmente quem saiu) e os 3 cadastros de teste |
| **240.124** | **quem está ativo hoje** |
| 229.450 | soma do dashboard: a [receita](../../pipelines/gold/db_employees/department_headcount_salary.sql) não filtra a lotação vigente e conta quem já passou pelo departamento |
| 207.114 | ativos **com departamento**: faltam os 33.010 dos Capítulos 2 e 3 |

## Capítulo 7: por departamento, e o salário de Sales

**"Quantos por departamento?"** O analista prefere o ouro, mas só quando a tabela tem a mesma definição **e** as regras dela passam. As regras do [contrato do ouro](../../contracts/db_employees/contract-gold.odcs.yaml) rodaram na hora:

- `gold.department_headcount_salary`, a tabela do dashboard, **reprova** em todos os 7 departamentos. Fica de fora.
- `gold.department_salary_benchmark` passa em tudo e conta exatamente "lotação e salário vigentes". É a fonte.

| Departamento | Funcionários hoje |
|---|---|
| Development | 61.386 |
| Production | 53.304 |
| Sales | 37.701 |
| Marketing | 14.842 |
| Quality Management | 14.546 |
| Human Resources | 12.898 |
| Finance | 12.437 |
| Logistic, Customers Relationship, Architecture | 0 (sem nenhuma linha de lotação) |

A prova foi refazer a conta na prata com uma consulta própria: mesmos números, soma 207.114. A ressalva vem junto: essa soma **não** é o total de funcionários, porque 33.010 ativos não têm departamento.

**"Qual o salário médio atual em Sales?"** **88.852,97**, a média do salário vigente das 37.701 pessoas lotadas hoje em Sales, conferida na prata. O dashboard mostrava 88.842,16 e 42.000 pessoas, porque também conta quem já saiu de Sales. A diferença é pequena na média, mas são 4.299 pessoas a mais no headcount. Duas ressalvas: o contrato diz que o valor é "provável taxa anual", ainda não confirmada; e a média dos ativos sem departamento é menor (67.579,06). Se parte deles é de Sales, a média muda, e os dados não dizem quanto.

As três respostas, com o SQL e as provas, estão em [answers.md](../../reports/db_employees/answers.md).

## O que ficou para o humano

- [ ] **Time da carga:** conferir na fonte as lotações e os gerentes de Logistic, Customers Relationship e Architecture, e recarregar. Até lá, todo número por departamento omite 24.023 ativos.
- [ ] **RH:** alguém ativo pode ficar sem departamento? A resposta decide o que fazer com os 8.987.
- [ ] **Dono do cadastro:** confirmar que os ids 500000-500002 são teste e rodar (ou não) o script da triagem.
- [x] **Dono do contrato:** reescrever a regra de sobreposição. Feito no contrato v0.2.0: a regra `lotacao_sem_sobreposicao` desempata por `to_date` e passa com 0. O humano decidiu que lotação de dia único é registro válido.
- [ ] **People Analytics:** o dashboard (`department_headcount_salary`) reprova no próprio contrato do ouro; a correção da receita passa pela revisão de SQL e por aprovação humana.
- [ ] **Todos:** dar um dono ao contrato. Ele continua em `draft`, e "funcionário de hoje = quem tem salário vigente" é uma suposição até alguém assinar.

## Bastidores: como esta história foi produzida

- Um agente sem contexto anterior seguiu o [AGENTS.md](../../AGENTS.md) e o [ROUTE.md](../../ROUTE.md): `contract-triage` sobre o `limitations` do contrato e depois `contract-ask` para as três perguntas. Ele não leu triagens, respostas ou notas de execuções anteriores antes de terminar a investigação.
- Toda consulta passou por `tools/db.ps1`, que só executa leitura: na origem (`-Engine pg`), na prata e no ouro (`-Engine duckdb -Layer silver|gold`). Os SQLs do analista passaram por `tools/sql_rules.py` antes de rodar, sem achados.
- As regras do ouro vieram de `tools/contract_compile.py contracts/db_employees/contract-gold.odcs.yaml --dialect duckdb --files`. Passaram 22 de 23; falhou `headcount_atual_por_departamento`.
- Os números-chave (300.027, 240.124, 207.114, 29.923 e 88.852,97) foram conferidos duas vezes, na origem e na prata, e bateram.
- Nada foi escrito no banco. O único script de mudança está comentado, na triagem, para um humano decidir.
- Funcionários aparecem só por id; os cadastros de teste nunca pelo nome.
