# Conformidade: pagila

Gerado pelo `contract-check`. Uma seção por camada, da origem ao ouro; cada uma é conferida contra o seu contrato e contra a camada anterior. Descartável: rodar o agente de novo reescreve este arquivo.

| camada | contrato | veredito |
|---|---|---|
| origem (banco) | [contract.odcs.yaml](../../contracts/pagila/contract.odcs.yaml) | CUMPRE |
| bronze (`lake/bronze`) | o mesmo | CUMPRE |
| prata (`lake/silver`) | o mesmo | CUMPRE |
| ouro (`lake/gold`) | [contract-gold.odcs.yaml](../../contracts/pagila/contract-gold.odcs.yaml) | NÃO CUMPRE |

## Origem · 2026-12-03 · contrato v0.1.0 (draft)
**Veredito: CUMPRE** · drift: 0 · regras: 9/9 passando

Nenhum drift: 48 colunas em 7 tabelas, 7 PKs (incluindo a ordem de `film_actor (actor_id, film_id)` e `payment (payment_date, payment_id)`) e 7 relacionamentos conferem com o catálogo (as FKs de `payment` existem só nas 7 partições, com o mesmo alvo). O domínio `year` de `film.release_year` mantém a CHECK 1901..2155 e o enum `mpaa_rating` mantém G, PG, PG-13, R, NC-17.

Ressalva: o contrato é `draft` e "cumprir" vale só para o que ele promete. Os 5 PROBLEMAS CONHECIDOS em `description.limitations` (pagamentos de outro cliente no rental 4591, 6 pagamentos no mesmo aluguel, 91% dos `payment_date` anteriores ao `rental_date`, `active`×`activebool` divergente em 15 clientes, 438 sobreposições de aluguel da mesma cópia) continuam fora das regras até o humano decidir se o problema é o dado ou a regra.

## Bronze · 2026-12-18 · contrato v0.1.0 (draft)
**Veredito: CUMPRE** · drift: 0 · regras: 16/16 passando · completude: 7/7 tabelas iguais à origem

Bronze em `lake/bronze/pagila/`, carga de 2026-12-18 (`pipelines/bronze_load.py`), lida pelo `tools/db.ps1 -Engine duckdb` com o SQL de `tools/contract_compile.py --dialect duckdb --files`.

### Schema drift
Nenhum: 48 colunas em 7 tabelas conferem em nome e tipo (Parquet não guarda nulidade nem tamanho; a nulidade foi medida pelas regras `obrigatorias.<tabela>`, todas com 0 nulos). Chaves e FKs não existem em Parquet: a completude abaixo substitui essa parte.

### Regras de qualidade
Todas as regras portáveis passam na bronze, incluindo as `obrigatorias.<tabela>` (7). Nenhuma falha, então não há o que separar entre "só na bronze" e "herdado da origem".

### Completude (bronze × origem)
Origem contada em 2026-12-18: COUNT(*) no PostgreSQL. Bronze = `_lake.loads.rows` da carga mais recente.

| tabela | load_date | bronze | origem | resultado |
|---|---|---|---|---|
| public.actor | 2026-12-18 | 200 | 200 | conforme |
| public.customer | 2026-12-18 | 599 | 599 | conforme |
| public.film | 2026-12-18 | 1.000 | 1.000 | conforme |
| public.film_actor | 2026-12-18 | 5.462 | 5.462 | conforme |
| public.inventory | 2026-12-18 | 4.581 | 4.581 | conforme |
| public.payment | 2026-12-18 | 16.049 | 16.049 | conforme |
| public.rental | 2026-12-18 | 16.044 | 16.044 | conforme |

Conferência extra (barata, no DuckDB): nenhuma PK do contrato repete na bronze, então contagens iguais não escondem duplicata compensando falta.

### O que fazer
- Nada na carga. Atualidade: todas as tabelas são da carga de hoje (2026-12-18); o contrato não tem SLA.
- "Cumpre" vale só para o que o contrato `draft` promete: os PROBLEMAS CONHECIDOS do `limitations` seguem com o humano.

## Prata · 2026-12-18 · contrato v0.1.0 (draft)
**Veredito: CUMPRE** · drift: 0 · regras: 16/16 passando · completude: 7/7 tabelas iguais à bronze

Prata em `lake/silver/pagila/`, gerada por `pipelines/silver_transform.py` pelo padrão do lake (`docs/padrao-lake.md`) a partir da bronze de 2026-12-18; conferida com o contrato da origem (`--dialect duckdb --files`, `tools/db.ps1 -Engine duckdb -Layer silver`).

### Schema drift
Nenhum: 48 colunas em 7 tabelas conferem em nome e tipo com o contrato da origem (a limpeza não renomeia nem muda tipos; o fuso e os inteiros sem sinal mudam o tipo físico, não o lógico).

### Regras de qualidade
Todas as regras portáveis passam na prata, incluindo as `obrigatorias.<tabela>` (7). Nenhuma falha nova em relação à bronze.

### Completude (prata × bronze)
A prata nunca filtra linhas: comparação com `_lake.loads.rows` da bronze na mesma `load_date`.

| tabela | load_date | prata | bronze | resultado |
|---|---|---|---|---|
| public.actor | 2026-12-18 | 200 | 200 | conforme |
| public.customer | 2026-12-18 | 599 | 599 | conforme |
| public.film | 2026-12-18 | 1.000 | 1.000 | conforme |
| public.film_actor | 2026-12-18 | 5.462 | 5.462 | conforme |
| public.inventory | 2026-12-18 | 4.581 | 4.581 | conforme |
| public.payment | 2026-12-18 | 16.049 | 16.049 | conforme |
| public.rental | 2026-12-18 | 16.044 | 16.044 | conforme |

### O que o padrão mudou (`info`)
| tabela | valores alterados (regra do padrão) |
|---|---|
| public.actor | `last_update` fuso para utc: 200 |
| public.customer | `last_update` fuso para utc: 599 |
| public.film | `last_update` fuso para utc: 1.000 |
| public.film_actor | `last_update` fuso para utc: 5.462 |
| public.inventory | `last_update` fuso para utc: 4.581 |
| public.payment | `payment_date` fuso para utc: 16.049 |
| public.rental | `rental_date` fuso para utc: 16.044; `return_date` fuso para utc: 16.044; `last_update` fuso para utc: 16.044 |

### O que fazer
- Nada na transformação. Atualidade: todas as tabelas são da bronze de 2026-12-18.
- "Cumpre" vale só para o que o contrato `draft` promete: os PROBLEMAS CONHECIDOS do `limitations` seguem com o humano.

## Ouro · 2026-12-18 · contrato `pagila-ouro` v0.1.0 (draft)
**Veredito: NÃO CUMPRE** · drift: 0 · regras: 14/16 passando · tabelas ausentes: 0

Ouro em `lake/gold/pagila/`, gerado por `pipelines/gold_build.py` com as receitas **originais** de `pipelines/gold/pagila/`, conferido com `contracts/pagila/contract-gold.odcs.yaml` (`tools/db.ps1 -Engine duckdb -Layer gold`, que monta também a prata). As reconciliações são a promessa do cabeçalho de cada receita, medida contra a prata.

### Tabelas
| tabela | linhas | prata usada | consumidor |
|---|---|---|---|
| gold.actor_filmography_stats | 20 | `public.actor`, `public.film`, `public.film_actor`, `public.inventory`, `public.rental` | página pública de atores do site |
| gold.customer_revenue_summary | 599 | `public.customer`, `public.payment`, `public.rental` | campanhas de fidelização (CRM) |
| gold.film_rental_benchmark | 475 | `public.film`, `public.inventory`, `public.rental` | relatório semanal de reposição de estoque |
| gold.monthly_top_customers | 20 | `public.customer`, `public.payment`, `public.rental` | dashboard de retenção (analytics) |

### Reconciliação com a prata
| tabela | regra | medido | esperado | resultado |
|---|---|---|---|---|
| gold.actor_filmography_stats | `filmografia_completa`: Total de filmes = filmes do ator em film_actor na prata | 11 | = 0 | **FALHA** |
| gold.customer_revenue_summary | `alugueis_2022_por_cliente`: Aluguéis de cada cliente = aluguéis de 2022 na prata | 1 | = 0 | **FALHA** |
| gold.film_rental_benchmark | `acima_da_media`: Todo filme listado está acima da média de aluguéis por filme da prata | 0 | = 0 | passa |
| gold.monthly_top_customers | `receita_2022_por_cliente`: Receita de cada cliente = pagamentos dos aluguéis de 2022 na prata | 0 | = 0 | passa |

Grão, volume e `obrigatorias.<tabela>`: passam em todas as tabelas geradas.

### Onde nasceu e o que fazer
A prata cumpre o contrato da origem (seção anterior), então cada falha abaixo nasceu na **receita**. A correção é decisão humana: o `sql-review` já descreveu cada defeito e a correção sugerida em [review.md](review.md).

- `filmografia_completa` (medido 11): ver `actor_filmography_stats.sql:8` no review.
- `alugueis_2022_por_cliente` (medido 1): ver `customer_revenue_summary.sql:11` no review.
- Ressalvas herdadas, que o ouro não corrige (do `limitations`): Datas da prata em UTC. Pendente na origem: o pagamento é do cliente do aluguel ou de payment.customer_id (rental 4591). As tabelas sem id (actor_filmography_stats, customer_revenue_summary) são conferidas pelo nome; há homônimos fora do top 20 (dois SUSAN DAVIS).
