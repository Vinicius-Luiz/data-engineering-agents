## SQL Review: pipelines/gold/pagila/*.sql (postgres)
4 arquivo(s) · 🔴 1 erro(s) · 🟡 2 aviso(s) · 🔵 4 info · schema: consultado em banco pagila (PostgreSQL 16, 2026-12-03) · contrato: `pagila-locadora` v0.1.0 (draft, ainda não aprovado)
> Revisão feita no dialeto da origem (PostgreSQL), antes de a query virar receita do ouro. A receita em `pipelines/gold/` só traduziu a sintaxe para o DuckDB (nota no fim de cada `.sql`), então os achados de lógica valem nela.

Todas as 4 queries compilam (`EXPLAIN` no banco real).

### 🟡 `actor_filmography_stats.sql:8` · correctness
`total_filmes` deveria ser a filmografia do ator (cabeçalho, linha 1: "Estatísticas de filmografia por ator: total de filmes"), mas é contado depois dos `JOIN` internos com `inventory` e `rental` e do filtro `r.return_date IS NOT NULL` (linhas 13-15): só entram filmes que têm cópia e já tiveram um aluguel devolvido. No banco, 132 dos 200 atores saem com filmes a menos (216 pares ator-filme somem), 15 deles no top 20 (até 3 filmes a menos cada). O contrato registra 42 filmes sem nenhuma cópia em `inventory`. O mesmo filtro tira de `total_alugueis` os 183 aluguéis ainda em aberto, o que não muda quem está no top 20 hoje.
**Sugestão:** contar filmes e aluguéis em agregações separadas:
```sql
WITH filmes AS (SELECT actor_id, COUNT(*) AS total_filmes FROM film_actor GROUP BY actor_id),
alugueis AS (
    SELECT fa.actor_id, COUNT(*) AS total_alugueis
    FROM film_actor fa
    JOIN inventory i ON i.film_id = fa.film_id
    JOIN rental    r ON r.inventory_id = i.inventory_id
    GROUP BY fa.actor_id)
SELECT a.first_name || ' ' || a.last_name AS ator, f.total_filmes,
       COALESCE(al.total_alugueis, 0) AS total_alugueis,
       DENSE_RANK() OVER (ORDER BY COALESCE(al.total_alugueis, 0) DESC) AS posicao_ranking
FROM actor a
JOIN filmes f ON f.actor_id = a.actor_id
LEFT JOIN alugueis al ON al.actor_id = a.actor_id
ORDER BY posicao_ranking, a.actor_id
LIMIT 20;
```
(Mantenha `WHERE r.return_date IS NOT NULL` só se "aluguéis gerados" significar aluguéis concluídos.)

### 🔵 `actor_filmography_stats.sql:24` · correctness
`ORDER BY posicao_ranking LIMIT 20` com `DENSE_RANK` corta empates de forma arbitrária: hoje há 21 atores com posição até 17 e dois empatados na 17ª, então um deles aparece ou some na página pública conforme o plano de execução.
**Sugestão:** desempate determinístico (`ORDER BY posicao_ranking, a.actor_id`) ou filtre por posição (`WHERE posicao_ranking <= 17`) em vez de `LIMIT`.

### 🔴 `customer_revenue_summary.sql:11` · cardinality
`COUNT(r.rental_id)` e `SUM(p.amount)` vêm depois do `JOIN payment` 1:N: nem o banco nem o contrato garantem um pagamento por aluguel (FK `payment.rental_id → rental.rental_id`, sem unique). O contrato (draft) lista nos PROBLEMAS CONHECIDOS o rental 4591, com 6 pagamentos, 5 deles de outros clientes. Resultado hoje: o cliente 182 sai com 31 aluguéis (tem 26) e receita 107,69 (os pagamentos dele somam 97,74; os 9,95 restantes são de 5 outros clientes, que perdem esse valor).
**Sugestão:** agregar `payment` por aluguel antes do join (como faz `monthly_top_customers.sql`). Isso também corrige os dois achados 🔵 abaixo:
```sql
SELECT c.customer_id,
       c.first_name || ' ' || c.last_name AS cliente,
       COUNT(*)                     AS total_alugueis,
       SUM(COALESCE(p.valor, 0))    AS receita_total
FROM customer c
JOIN rental r ON r.customer_id = c.customer_id
LEFT JOIN (SELECT rental_id, SUM(amount) AS valor FROM payment GROUP BY rental_id) p ON p.rental_id = r.rental_id
WHERE r.rental_date >= '2022-01-01' AND r.rental_date < '2023-01-01'
GROUP BY c.customer_id, c.first_name, c.last_name
ORDER BY receita_total DESC;
```
Atribuir o pagamento ao cliente do aluguel ou a `payment.customer_id` é decisão de negócio pendente no contrato.

### 🔵 `customer_revenue_summary.sql:12` · SR005
Função aplicada à coluna no filtro (`EXTRACT(YEAR FROM r.rental_date)`): impede uso de índice/partição.
**Evidência:** `rental` tem o índice único `(rental_date, inventory_id, customer_id)`, que um filtro por intervalo poderia usar; com 16 mil linhas o custo hoje é pequeno.
**Sugestão:** Reescreva como intervalo sobre a coluna crua (col >= x AND col < y).

### 🔵 `customer_revenue_summary.sql:13` · correctness
`GROUP BY c.first_name, c.last_name` agrupa por nome, não por cliente: `customer` não tem unique no nome, e dois clientes homônimos virariam uma linha. Hoje não há homônimos (599 clientes), mas a saída também não traz `customer_id`, que o CRM precisa para acionar a campanha.
**Sugestão:** `GROUP BY c.customer_id, c.first_name, c.last_name` e `c.customer_id` no `SELECT` (veja o SQL do achado 🔴).

### 🔵 `film_rental_benchmark.sql:10` · cardinality
A consulta externa agrupa por `f.title` e a média (linha 18) por `f2.film_id`: `film.title` não tem unique no banco, então dois filmes com o mesmo título seriam somados e comparados com uma média por filme. Hoje há 0 títulos repetidos em 1.000 (regra `film_title_unico` do contrato, `warning`).
**Sugestão:** `GROUP BY f.film_id, f.title`.

### 🟡 `monthly_top_customers.sql:1` · correctness
O cabeçalho promete "Ranking mensal dos 20 clientes com maior receita em 2022", mas o SQL não tem mês: `alugueis_2022` agrupa só por `customer_id` (linha 18) e o `RANK()` (linha 25) é um único ranking do ano. Os aluguéis de 2022 cobrem 5 meses (fev, mai, jun, jul, ago), com 2.466 pares cliente-mês, que o dashboard não recebe.
**Sugestão:** incluir o mês na granularidade e ranquear dentro dele:
```sql
alugueis_2022 AS (
    SELECT r.customer_id, date_trunc('month', r.rental_date) AS mes,
           COUNT(r.rental_id) AS qtd_alugueis, SUM(COALESCE(p.valor, 0)) AS receita
    FROM rental r
    LEFT JOIN pagamentos p ON p.rental_id = r.rental_id
    WHERE r.rental_date >= '2022-01-01' AND r.rental_date < '2023-01-01'
    GROUP BY r.customer_id, date_trunc('month', r.rental_date)
), ranqueado AS (
    SELECT a.*, RANK() OVER (PARTITION BY a.mes ORDER BY a.receita DESC) AS ranking FROM alugueis_2022 a
)
SELECT c.customer_id, c.first_name || ' ' || c.last_name AS cliente, k.mes, k.qtd_alugueis, k.receita, k.ranking
FROM ranqueado k JOIN customer c ON c.customer_id = k.customer_id
WHERE k.ranking <= 20
ORDER BY k.mes, k.ranking;
```

**Notas:**
- O parser (`sql_rules.py`) leu os 4 arquivos sem `notes`; só SR005 disparou.
- "Receita em 2022" é filtrada por `rental_date` nas duas queries de receita. O contrato registra que `payment_date` não acompanha `rental_date` (91% dos pagamentos são anteriores ao aluguel). Como todos os aluguéis e pagamentos são de 2022, a escolha não muda o resultado hoje; com dados de outros anos, receita por data de pagamento e por data de aluguel vão divergir. Não apontado por falta de evidência da intenção.
- `film_rental_benchmark.sql`: "relatório semanal" é cadência, não escopo; a contagem sem filtro de data não foi apontada. A média ignora os 42 filmes sem cópia (todo filme com cópia tem aluguel), o que é defensável.
- `monthly_top_customers.sql` já agrega `payment` por `rental_id` antes do join (sem fan-out). Como em `customer_revenue_summary.sql`, a receita do rental 4591 (9,95 de outros clientes) vai para o cliente 182; isso depende da decisão pendente no contrato.
- Limites de data como `'2022-01-01'` contra `timestamptz` usam o fuso da sessão (America/Sao_Paulo); sem efeito hoje (nenhum dado perto da virada do ano).
- `actor_filmography_stats.sql` mostra só o nome do ator: há dois "SUSAN DAVIS" (posições 41 e 131), fora do top 20 hoje.
