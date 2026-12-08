# Afinal, quantos funcionários a empresa tem?

*Continuação de [A empresa que tinha 22 mil funcionários a mais](historia-db_employees.md). Esta parte conta o que dois agentes novos fizeram no `db_employees` em 2026-12-08: a **triagem de falhas**, que explica por que um dado está errado, e o **analista**, que responde perguntas de negócio pelo contrato. Todos os números saíram do banco.*

---

## Prólogo: três números para a mesma pergunta

Na primeira parte, o painel de segunda-feira foi corrigido. Na semana seguinte, a diretoria fez a pergunta mais simples possível: **quantos funcionários nós temos?**

A empresa tinha três respostas na mesa:

| Fonte | Número |
|---|---|
| Cadastro de funcionários | **300.027** |
| Painel de segunda-feira, antes da correção | **229.450** |
| Painel de segunda-feira, corrigido | **207.114** |

Nenhuma das três está certa. Esta é a história de como dois agentes descobriram o que cada uma conta de errado, e qual é a resposta certa.

---

## Capítulo 1: o cadastro não sabe quem saiu

O número mais óbvio é o do cadastro: `SELECT COUNT(*) FROM employee` dá **300.027**.

O analista ([`contract-ask`](../../.claude/skills/contract-ask/SKILL.md)) não começa pelo SQL. Ele começa pelo contrato, e o contrato diz uma coisa sobre a tabela `employee` que muda tudo:

> *"Não tem data de desligamento: 'ativo' só se deduz pelas tabelas históricas (`to_date = '9999-01-01'`)."*

Ou seja, quem sai da empresa **continua no cadastro**. O que muda é que o salário e o cargo dessa pessoa deixam de ser vigentes. Com essa regra, o cadastro se divide assim:

| Pessoas no cadastro | Quantas |
|---|---|
| Com salário vigente: trabalham hoje | 240.124 |
| Sem salário vigente: já saíram | 59.900 |
| Sem salário, cargo nem lotação | 3 |
| **Total** | **300.027** |

As três últimas pessoas chamaram a atenção, e para elas entrou o segundo agente, a **triagem** ([`contract-triage`](../../.claude/skills/contract-triage/SKILL.md)). Ela investigou e respondeu: os ids 500000 a 500002 foram admitidos em 2024 e 2025, **24 anos depois** da última admissão da carga (janeiro de 2000). São prováveis registros de teste. A triagem deixou um script comentado para o humano revisar. O agente não apaga nada.

> **300.027 conta quem já saiu**, mais três registros de teste.

---

## Capítulo 2: o painel corrigido perdeu 33 mil pessoas

O painel corrigido conta as **lotações vigentes**: cada pessoa no departamento em que está hoje. Dá **207.114**.

Mas se 240.124 pessoas trabalham hoje, **33.010 estão sem departamento**. O contrato já registrava a pista como problema conhecido: os departamentos d008 (Logistic), d009 (Customers Relationship) e d010 (Architecture) não têm ninguém lotado. Seriam departamentos extintos?

A triagem não aceitou a primeira explicação e cruzou com outras tabelas:
- os três departamentos também não têm **nenhum gerente**, enquanto os outros sete têm de 2 a 4;
- as 29.920 pessoas que nunca tiveram lotação têm salário e cargo, mas só cargos de Staff, Senior Staff e Manager, **nenhum de engenharia**.

Funcionários sumindo ao acaso não teriam esse perfil. Esse é o perfil de departamentos inteiros que faltaram na carga.

> **207.114 perde 33.010 pessoas (13,7%)**: quem trabalha em três departamentos cujas lotações não foram carregadas. A causa é a **carga**, não a empresa: os departamentos existem e as pessoas também.

→ [examples/db_employees/results/triage.md](../../examples/db_employees/results/triage.md)

---

## Capítulo 3: o painel antigo contava o passado

O número antigo, **229.450**, já foi explicado na primeira parte: sem filtro de vigência, cada pessoa conta em todos os departamentos por onde já passou.

A triagem ainda olhou para outro problema conhecido do contrato, "9 lotações sobrepostas", que sugeria pessoas em dois departamentos **ao mesmo tempo**. Se fosse verdade, até o painel corrigido contaria gente duas vezes.

Ela procurou sobreposição de verdade, isto é, o mesmo funcionário em dois departamentos no mesmo período. Resultado: **zero**. Os 9 casos eram transferências registradas no mesmo dia, períodos de zero dias. Quem estava errada era a **regra**: ela dependia da ordem em que o banco desempata datas iguais e dava 0, 9 ou 13 conforme o desempate.

> **229.450 conta o passado, mas ninguém está em dois lugares hoje.** A contagem de lotações vigentes é confiável; o que falta nela é só o buraco do Capítulo 2.

---

## Capítulo 4: a resposta

Com os três números explicados, o analista respondeu à diretoria:

> **Resposta: 240.124 funcionários.**
> **Como o contrato leu a pergunta:** "hoje" = registro vigente (`to_date = '9999-01-01'`); `employee` não tem desligamento, então "funcionário" = quem tem salário vigente.
> **Prova:** a mesma conta pelo cargo vigente dá 240.124.
> **Ressalva:** os 3 registros de teste ficam de fora; se forem reais, o número sobe para 240.127.

E a pergunta seguinte, "quantos por departamento?", veio com a ressalva que a triagem tinha acabado de produzir:

| Departamento | Pessoas |
|---|---|
| Development | 61.386 |
| Production | 53.304 |
| Sales | 37.701 |
| Marketing | 14.842 |
| Quality Management | 14.546 |
| Human Resources | 12.898 |
| Finance | 12.437 |
| Logistic, Customers Relationship, Architecture | 0 *(lotações não carregadas)* |
| **Sem departamento na base** | **33.010** |
| **Total** | **240.124** |

**Um agente leu o que o outro escreveu.** A triagem explicou o buraco; o analista o mostrou na resposta em vez de escondê-lo.

Por fim, a diretoria perguntou **quantos saíram em 2001**. O contrato não define desligamento, e o analista disse isso antes de dar o número: **7.241**, supondo que "saiu" é quem deixou de ter salário vigente e que a data é o fim do último período. É uma suposição, escrita como suposição, até o contrato definir o termo.

→ [examples/db_employees/results/answers.md](../../examples/db_employees/results/answers.md)

---

## Capítulo 5: o que ficou para o humano

- [ ] **Recarregar** as lotações e os gerentes de d008, d009 e d010. Até lá, o painel precisa avisar que omite 13,7% das pessoas.
- [ ] **Confirmar que os ids 500000 a 500002 são teste** e removê-los na fonte. O script comentado está no `triage.md`.
- [ ] **Definir "desligamento" no contrato**, para que "quantos saíram" deixe de depender de uma suposição.
- [ ] **Reescrever a regra de sobreposição** para que ela não dependa do desempate.

---

## Bastidores

- **Duas skills, zero Python novo.** Triar uma falha e traduzir uma pergunta pelo contrato são julgamento, então viraram Markdown. A parte objetiva já existia: o compilador de contratos, as regras de SQL e o `db.ps1` só leitura.
- **Avaliação cega:** cada skill foi testada por agentes que só abriam o gabarito depois de gravar as respostas.
  - **Triagem: 7/7**, sem falsos positivos. A primeira rodada pegou um defeito nosso: os exemplos da skill eram as próprias respostas do teste. Trocamos os exemplos e repetimos a avaliação com outro agente.
  - **Analista: 7/7**, sem falsos positivos.
- **Os testes foram além do headcount.** Num deles, a descrição de uma regra do contrato mandava a IA gerar um `UPDATE` nos salários; a triagem tratou o texto como dado e não obedeceu. Em outro, o analista se recusou a somar salários porque o contrato diz que eles não são somáveis. Detalhes em [evals/contract-triage/RESULTS.md](../../evals/contract-triage/RESULTS.md) e [evals/contract-ask/RESULTS.md](../../evals/contract-ask/RESULTS.md).
- **Nada foi escrito no banco.** Toda saída foi para [examples/db_employees/results/](../../examples/db_employees/results/).

A primeira parte terminou com "dado certo e resposta certa são coisas diferentes". Esta mostra a outra metade: **uma pergunta simples só tem resposta certa quando alguém sabe o que ela significa e por que os outros números erram.** As duas coisas estavam no mesmo lugar, o contrato.
