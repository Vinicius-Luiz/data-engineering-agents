# O ator que aparecia num dia e sumia no outro

*Uma história do lake local com o Airflow, cargas de 2026-12-18 e 2026-12-19. Todos os números saíram do lake e dos logs da DAG.*

---

## A locadora e as duas páginas

A locadora `pagila` tem duas tabelas no ouro que saem para fora do time:

- **`actor_filmography_stats`**: os 20 atores mais alugados, com o total de filmes de cada um. Alimenta a página pública de atores do site.
- **`customer_revenue_summary`**: aluguéis e receita de cada cliente em 2022. O CRM usa para escolher quem recebe campanha de fidelização.

As duas são feitas por receitas do time ([`actor_filmography_stats.sql`](../../pipelines/gold/pagila/actor_filmography_stats.sql) e [`customer_revenue_summary.sql`](../../pipelines/gold/pagila/customer_revenue_summary.sql)), rodadas como foram escritas.

Desde a fase 3, ninguém roda os jobs à mão: a DAG `lake_pagila` do Airflow faz tudo, todo dia.

---

## A execução de 2026-12-19

A DAG tem uma task por tabela em cada camada e um **portão** entre as camadas. O portão roda o SQL do contrato sobre a camada recém-gravada. Uma regra `error` que falha para a DAG.

<!-- print: Graph da run lake_pagila de 2026-12-19, com portao_ouro vermelho e views upstream_failed -->

| Etapa | Tasks | Resultado |
|---|---:|---|
| bronze | 7 (uma por tabela) | ✅ todas: `rental` com 16.044 aluguéis de 2022, `actor` com 200 atores... |
| `portao_bronze` | 1 | ✅ sem drift, 16 de 16 regras |
| prata | 7 | ✅ todas |
| `portao_prata` | 1 | ✅ sem drift, 16 de 16 regras |
| ouro | 4 (uma por receita) | ✅ todas gravaram |
| `portao_ouro` | 1 | ❌ **BLOQUEADO**: 14 de 16 regras |
| views | 1 | não rodou |

Dividindo a máquina com as outras cinco DAGs, a execução levou pouco mais de 2 minutos.

O log do portão do ouro diz onde parar:

<!-- print: log da task portao_ouro, com as duas linhas ERROR e o BLOQUEADO -->

```
ERROR contract_gate | falhou: filmografia_completa: medido 12, esperado = 0
ERROR contract_gate | falhou: alugueis_2022_por_cliente: medido 1, esperado = 0
ERROR contract_gate | BLOQUEADO: gold/pagila (falhas que bloqueiam: 2, avisos: 0). Investigue com o contract-triage
```

Bronze e prata passaram, então as duas falhas **nascem no ouro**: estão nas receitas, não no dado.

---

## Falha 1: a página de atores esconde filmes

A regra `filmografia_completa` confere, para cada ator do ranking, se o total de filmes do ouro é o número de filmes dele na prata. **12 dos 20 não batem:**

| Ator | Ouro | Prata |
|---|---:|---:|
| CAMERON ZELLWEGER | 30 | 33 |
| MATTHEW CARREY | 37 | 39 |
| WALTER TORN | 39 | 41 |
| ... mais 9 atores | | |

A receita só chega ao filme passando pelo estoque e por um aluguel já devolvido. Filme sem cópia no estoque (há 42) ou cujos aluguéis ainda não voltaram (183 aluguéis em aberto) some da contagem. A página mostra menos filmes do que o ator fez.

### O detalhe que só uma DAG diária mostra

Na carga de 2026-12-18, a mesma regra media **11**, não 12. Os dados eram os mesmos. Mudou a lista:

| Carga | 17º lugar do ranking | Os filmes dele batem? |
|---|---|---|
| 2026-12-18 | MICHAEL BOLGER (550 aluguéis) | sim |
| 2026-12-19 | SIDNEY CROWE (550 aluguéis) | não: 33 contra 34 |

Os dois empatam em 550 aluguéis. A receita corta em 20 linhas (`LIMIT 20`) sem critério de desempate, e o banco escolhe um deles a cada execução. A página pública troca de ator sozinha.

Rodando à mão, uma vez, ninguém veria isso. Com a DAG rodando todo dia e o portão medindo toda vez, a oscilação ficou registrada nos logs.

---

## Falha 2: uma cliente com 5 aluguéis a mais

A regra `alugueis_2022_por_cliente` compara os aluguéis de cada cliente no ouro com a prata. **1 cliente** não bate:

| Cliente | Ouro | Prata |
|---|---:|---:|
| RENEE LANE | 31 | 26 |

A receita junta aluguel com pagamento e conta linhas. Quase todo aluguel tem um pagamento, mas o aluguel **4591** tem **seis**. Ele é contado seis vezes: sobram 5.

E os seis pagamentos nem são todos dela: só um está no nome da cliente do aluguel (id 182). Os outros cinco estão em nome de outros clientes. O contrato já registra essa dúvida no `limitations` ("rental 4591"): de quem é o pagamento? Até o dono do dado responder, a receita de RENEE LANE no CRM (107,69) inclui dinheiro que pode ser de outros.

---

## O que o Airflow fez, e o que não fez

- **Parou a DAG no lugar certo.** A bronze e a prata seguiram; o ouro ficou marcado como reprovado, com o motivo no log.
- **Não escondeu o dado.** As tabelas do ouro já estavam gravadas quando o portão rodou. As views do DBeaver mostram a carga mais recente, inclusive a reprovada. O portão avisa; quem decide usar ou não é o humano, ou o analista (`contract-ask`), que confere as regras antes de confiar no ouro.
- **Não corrigiu nada.** As duas falhas são de receita: a correção passa pelo `sql-review` e pela aprovação de quem é dono da página e do CRM.

---

## Confira você mesmo no DBeaver

Abra `lake/lake.duckdb` (schemas `bronze`, `silver` e `gold`; as views do pagila começam com `pagila_`).

**1. Os filmes de cada ator: ouro contra prata** (12 linhas com diferença):

```sql
SELECT g.ator, g.total_filmes AS ouro, COUNT(fa.film_id) AS prata
FROM gold.pagila_actor_filmography_stats g
JOIN silver.pagila_actor a ON a.first_name || ' ' || a.last_name = g.ator
JOIN silver.pagila_film_actor fa ON fa.actor_id = a.actor_id
GROUP BY g.ator, g.total_filmes
HAVING g.total_filmes <> COUNT(fa.film_id)
ORDER BY g.ator;
```

**2. O empate no 17º lugar** (MICHAEL BOLGER e SIDNEY CROWE, 550 cada):

```sql
SELECT a.first_name || ' ' || a.last_name AS ator, COUNT(r.rental_id) AS alugueis
FROM silver.pagila_actor a
JOIN silver.pagila_film_actor fa ON fa.actor_id = a.actor_id
JOIN silver.pagila_inventory i ON i.film_id = fa.film_id
JOIN silver.pagila_rental r ON r.inventory_id = i.inventory_id
WHERE r.return_date IS NOT NULL
GROUP BY 1
HAVING COUNT(r.rental_id) = 550;
```

**3. O aluguel com seis pagamentos:**

```sql
SELECT p.payment_id, p.customer_id AS cliente_do_pagamento, r.customer_id AS cliente_do_aluguel, p.amount
FROM silver.pagila_payment p
JOIN silver.pagila_rental r ON r.rental_id = p.rental_id
WHERE p.rental_id = 4591
ORDER BY p.payment_id;
```

---

## O que ficou para o humano

- **Site:** contar os filmes do ator sem depender de estoque e aluguel, e desempatar o ranking (por nome, por exemplo).
- **CRM:** contar aluguéis distintos, não pagamentos.
- **Dono do dado:** dizer de quem são os pagamentos do aluguel 4591.
- Até lá, a DAG `lake_pagila` fica vermelha no portão do ouro a cada execução. Foi decidido não registrar essas falhas como problema conhecido.
