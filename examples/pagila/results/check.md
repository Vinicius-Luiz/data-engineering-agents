# Conformidade: pagila · 2026-12-03 · contrato v0.1.0 (draft)
**Veredito: CUMPRE** · drift: 0 · regras: 9/9 passando

Nenhum drift: 48 colunas em 7 tabelas, 7 PKs (incluindo a ordem de `film_actor (actor_id, film_id)` e `payment (payment_date, payment_id)`) e 7 relacionamentos conferem com o catálogo (as FKs de `payment` existem só nas 7 partições, com o mesmo alvo). O domínio `year` de `film.release_year` mantém a CHECK 1901..2155 e o enum `mpaa_rating` mantém G, PG, PG-13, R, NC-17.

Ressalva: o contrato é `draft` e "cumprir" vale só para o que ele promete. Os 5 PROBLEMAS CONHECIDOS em `description.limitations` (pagamentos de outro cliente no rental 4591, 6 pagamentos no mesmo aluguel, 91% dos `payment_date` anteriores ao `rental_date`, `active`×`activebool` divergente em 15 clientes, 438 sobreposições de aluguel da mesma cópia) continuam fora das regras até o humano decidir se o problema é o dado ou a regra.
