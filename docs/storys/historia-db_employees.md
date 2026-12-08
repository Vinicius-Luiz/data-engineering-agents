# A empresa que tinha 22 mil funcionários a mais

*Uma história real, contada a partir do que os agentes fizeram no banco `db_employees` em 2026-12-03. Todos os números saíram do banco; nenhum foi inventado para a história.*

---

## Prólogo: um número que ninguém questionou

Toda segunda-feira, o RH abre um painel com o headcount por departamento. Ele vem de `department_headcount_salary.sql`, uma query de 15 linhas que alguém escreveu há tempos e que nunca deu erro.

O painel diz que a empresa tem **229.450** pessoas lotadas.

A empresa tem **207.114**.

Ninguém percebeu, porque um número errado que não dá erro tem cara de número certo. Esta é a história de como dois agentes acharam esses 22.336 funcionários fantasmas, e de tudo o que foi construído para que eles conseguissem.

---

## Capítulo 1: o agente que só podia olhar

O primeiro problema de dar a uma IA acesso a um banco de RH é óbvio: **e se ela apagar alguma coisa?**

A resposta foi construída em três camadas, uma por cima da outra:

1. **No banco:** um usuário `agent` que só tem permissão de leitura ([setup/readonly_postgres.sql](../../setup/readonly_postgres.sql)). Mesmo que tudo o mais falhasse, o PostgreSQL recusaria a escrita.
2. **Na ferramenta:** toda consulta passa por [tools/db.ps1](../../tools/db.ps1), que recusa `INSERT`, `UPDATE`, `DROP` e afins antes de chegar ao banco, e lê a senha do `.env` sozinho. O agente nunca vê a senha.
3. **Nas regras:** o [AGENTS.md](../../AGENTS.md) diz que correção vira **script para o humano executar**, nunca ação do agente.

Com isso, o agente entrou no banco pela skill `db-connect` e começou a estudar o terreno com a `db-explore-schema`, só pelo catálogo, sem ler nenhuma linha de dado. Ele descobriu:

- 5 tabelas centrais: `employee`, `department`, `department_employee`, `title` e `salary`;
- que três delas são **históricas**: cada linha é um período, `[from_date, to_date]`;
- e a convenção que vai decidir esta história: **o registro vigente é o que tem `to_date = '9999-01-01'`**.

Ele anotou tudo em `.agent-notes/pg_db_employees.md`, para não precisar redescobrir na próxima vez.

---

## Capítulo 2: escrever a promessa

Um banco diz **o que existe**. Ele não diz **o que significa**. A coluna `salary.amount` é um inteiro, mas é o salário do mês? do ano? o valor pago? O banco não sabe.

Quem guarda o significado é um **contrato de dados**, no padrão aberto [ODCS v3.2.0](https://github.com/bitol-io/open-data-contract-standard). O agente o escreveu com a skill `contract-generate`, separando três tipos de informação:

| Tipo | Quem decide | Exemplo no contrato |
|---|---|---|
| **Fato** do catálogo | o banco | `salary` tem PK `(employee_id, from_date)`; `gender` é um enum `M`/`F` |
| **Regra** sugerida | o agente propõe, **os dados confirmam** | "no máximo uma lotação vigente por funcionário": testada, 0 violações em 286.897 linhas |
| **Decisão** de negócio | só o humano | dono, SLA, se `amount` é mesmo anual |

A segunda linha é o coração do método: **nenhuma regra entra no contrato sem ser testada nos dados**. Dezesseis regras passaram e entraram. As que falharam não foram descartadas nem afrouxadas: o agente as registrou em `description.limitations` como **problemas conhecidos**, para um humano decidir se o erro está no dado ou na regra:

> 1. **cobertura de lotação:** os departamentos **d008 (Logistic), d009 (Customers Relationship) e d010 (Architecture) não têm ninguém lotado**, nem no passado, e **33.010** funcionários com salário vigente não têm lotação vigente;
> 2. **sobreposição:** 9 lotações caem dentro de outro período do mesmo funcionário;
> 3. **cadastro incompleto:** 3 funcionários, admitidos em 2024 e 2025, não têm salário, cargo nem lotação.

E escreveu, na descrição de `amount`, o que ele **inferiu** sem poder confirmar: *"provável taxa anual; não é valor pago; não é aditivo entre períodos"*.

O contrato saiu com `status: draft`. **O agente nunca promove um contrato a `active`.** Prometer é papel de gente.

→ [examples/db_employees/results/contract.odcs.yaml](../../examples/db_employees/results/contract.odcs.yaml)

---

## Capítulo 3: conferir a promessa, sem IA

Um contrato só vale se alguém confere que ele está sendo cumprido. Aqui entra a peça mais nova do projeto, e a única que **deliberadamente não usa IA**.

Antes, o próprio LLM montava o SQL de checagem a cada execução. Funcionava, mas duas execuções podiam gerar SQL diferente, e não havia como testar isso. Agora existe um **compilador**, [tools/contract_compile.py](../../tools/contract_compile.py), que lê o YAML e devolve sempre o mesmo SQL:

```yaml
- id: salario_vigente_unico           # o que está no contrato...
  type: sql
  query: SELECT COUNT(*) FROM (SELECT employee_id FROM employees.salary
         WHERE to_date = '9999-01-01' GROUP BY employee_id HAVING COUNT(*) > 1) x
  mustBe: 0
```

```sql
-- ...vira uma linha do resultado, sempre no mesmo formato
SELECT 'salario_vigente_unico' AS regra, 'error' AS severidade, m.v AS medido,
       '= 0' AS esperado, CASE WHEN m.v = 0 THEN 1 ELSE 0 END AS passou
FROM (SELECT COUNT(*) AS v FROM (...) AS x) AS m
```

A mesma regra, com `--dialect duckdb` ou `--dialect databricks`, sai traduzida para essas plataformas pelo `sqlglot`. O contrato não muda quando a plataforma muda.

O agente rodou a skill `contract-check` e o banco respondeu:

> **Veredito: CUMPRE** · drift: 0 · regras: 16/16 passando

Aqui está a sutileza que separa um bom agente de um otimista: **CUMPRE não quer dizer que o dado é bom.** Quer dizer que o banco cumpre as promessas que fizemos. Os 3 problemas conhecidos continuam lá, e o relatório os repete, para ninguém confundir as duas coisas.

→ [examples/db_employees/results/check.md](../../examples/db_employees/results/check.md)

---

## Capítulo 4: o revisor que lia o contrato

Com o contrato pronto, entrou o segundo agente, o **SQL reviewer**, para revisar as 6 queries que leem esse banco. A skill `sql-review` trabalha em camadas, da mais barata para a mais cara.

**1. Regras determinísticas.** O [tools/sql_rules.py](../../tools/sql_rules.py) lê a árvore sintática de cada query e aplica 7 regras objetivas, sem gastar um token de IA. Achou um `SELECT *` na carga noturna e um `LIKE '%Engineer%'` que varre a tabela inteira.

**2. "Isso ao menos roda?"** O agente pediu ao banco o plano de execução de cada query, sem executá-las. Duas falharam:

```
não existe a função round(double precision, integer)
```

O `PERCENTILE_CONT` devolve `double precision`, e no PostgreSQL o `ROUND(x, 2)` só existe para `numeric`. Os relatórios `department_salary_benchmark.sql` e `salary_trend_2000_2009.sql` **nunca rodaram**. Nenhuma leitura humana pegaria isso; o banco pegou em segundos.

**3. O schema e o contrato como prova.** Foi aqui que os fantasmas apareceram. A query do painel de segunda-feira faz:

```sql
JOIN employees.department_employee de ON de.department_id = d.id   -- sem filtro de vigência
```

O revisor não precisou adivinhar a regra de negócio. O contrato dizia, com todas as letras: **"vigente = `to_date = '9999-01-01'`. Para 'atual' ou 'ativo', filtre por isso."** Sem o filtro, cada pessoa é contada em **todos os departamentos por onde já passou**. Ele foi ao banco medir:

| | Painel | Realidade |
|---|---|---|
| Pessoas lotadas | 229.450 | 207.114 |
| Funcionários contados em 2+ departamentos | 13.349 | 0 |
| Development | 68.392 | 61.386 |

**+10,8%.** Os 22 mil fantasmas tinham nome: eram ex-integrantes de cada departamento.

O mesmo contrato derrubou mais uma query. `employee_total_compensation.sql` soma `amount` para calcular quanto cada pessoa recebeu na carreira. Mas o contrato diz que `amount` é uma **taxa**, não um valor pago. Somar taxas de períodos de durações diferentes superestima o total em 3% a 6% nos três primeiros do ranking.

E um último detalhe, que não é erro de SQL: a "série histórica 2000–2009" só tem dados até **2002-08-01**. O SQL está certo, mas o gráfico terá 3 pontos em vez de 10. O revisor não marcou isso como achado; deixou nas Notas, como aviso para a área de finanças.

> **🔴 4 erros · 🟡 3 avisos · 🔵 1 info**, cada um com a linha, a evidência e o SQL corrigido.

→ [examples/db_employees/results/review.md](../../examples/db_employees/results/review.md)

---

## Capítulo 5: o que ficou para o humano

Os agentes pararam exatamente onde deviam parar. O que sobrou é decisão de gente:

- [ ] **Corrigir as 4 queries com erro.** O SQL corrigido está no `review.md`; quem aplica é o time.
- [ ] **Decidir os 3 problemas conhecidos.** Os departamentos d008 a d010 estão vazios por erro de carga, ou foram extintos?
- [ ] **Confirmar que `amount` é anual.** Se for, a regra de compensação muda.
- [ ] **Preencher dono e SLA, e promover o contrato a `active`.** A partir daí, qualquer mudança passa pelo `contract-diff`, que diz quem quebra antes de quebrar.

---

## Bastidores: como esta história foi produzida

- **Nenhum agente sabia o resultado de antemão.** Cada banco teve um agente próprio, iniciado sem o contexto da conversa em que o projeto foi construído. Ele tinha só o [AGENTS.md](../../AGENTS.md), o [ROUTE.md](../../ROUTE.md), as skills e as ferramentas.
- **As skills são Markdown, não código.** O que exige julgamento (ler uma query, entender uma regra de negócio) está em `.claude/skills/`. O que é objetivo (regras de SQL, compilar o contrato, bloquear escrita) virou código pequeno e testado: 97 testes no pytest.
- **Nada foi escrito no banco.** Toda saída foi para `examples/<banco>/results/`.

O mesmo processo rodou nos outros cinco bancos:

| Banco | Contrato | Regras | Veredito | Revisão | O achado que mais pesou |
|---|---|---|---|---|---|
| **db_employees** | 5 tabelas | 16 | CUMPRE | 🔴 4 · 🟡 3 · 🔵 1 | headcount +10,8% sem filtro de vigência |
| AdventureWorks2025 | 8 tabelas | 8 | CUMPRE | 🔴 3 · 🟡 1 · 🔵 2 | produto cartesiano de ~10 bilhões de linhas; receita com imposto e frete (+12,2%) |
| pagila | 7 tabelas | 9 | CUMPRE | 🔴 1 · 🟡 2 · 🔵 4 | receita do cliente inflada pelo join 1:N; 91% dos pagamentos antes do aluguel |
| StackOverflow2010 | 3 tabelas | 4 | CUMPRE | 🔴 2 · 🟡 2 · 🔵 1 | `WHERE` que anula o `LEFT JOIN`; sem varrer os 6,7 GB de `Posts` |
| northwind | 6 tabelas | 15 | CUMPRE | 🔴 1 · 🟡 3 · 🔵 1 | produto cartesiano: 61.698 linhas em vez de 678 |
| chinook | 6 tabelas | 5 | CUMPRE | 🔴 1 · 🟡 1 · 🔵 1 | receita por gênero 2,46× maior por causa das playlists |

Todos os bancos **cumprem** seus contratos, e todos têm queries que **mentem** sobre eles. Essa é a lição da história inteira: **dado certo e resposta certa são coisas diferentes**. O contrato protege a primeira; o revisor, a segunda. E os dois só funcionam juntos porque um lê o que o outro escreveu.

→ Continua em [Afinal, quantos funcionários a empresa tem?](historia-db_employees-2.md): a triagem dos problemas conhecidos e o analista que responde pelo contrato.
