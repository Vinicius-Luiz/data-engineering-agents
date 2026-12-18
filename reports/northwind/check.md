# Conformidade: northwind

Gerado pelo `contract-check`. Uma seção por camada, da origem ao ouro; cada uma é conferida contra o seu contrato e contra a camada anterior. Descartável: rodar o agente de novo reescreve este arquivo.

| camada | contrato | veredito |
|---|---|---|
| origem (banco) | [contract.odcs.yaml](../../contracts/northwind/contract.odcs.yaml) | CUMPRE |
| bronze (`lake/bronze`) | o mesmo | CUMPRE |
| prata (`lake/silver`) | o mesmo | CUMPRE |
| ouro (`lake/gold`) | [contract-gold.odcs.yaml](../../contracts/northwind/contract-gold.odcs.yaml) | NÃO CUMPRE |

## Origem · 2026-12-03 · contrato v0.1.0 (draft)
**Veredito: CUMPRE** · drift: 0 · regras: 15/15 passando

Nenhum drift: 62 colunas (6 tabelas), 6 chaves primárias e 6 relacionamentos conferem com o banco (PostgreSQL 16, `public`). As FKs `orders.ship_via → shippers` e `products.supplier_id → suppliers` existem no banco e já estão citadas na `description` (tabelas-pai fora do contrato). O contrato não declara faixas nem `enum` vindos de CHECK (o banco não tem CHECK nessas tabelas).

### Regras de qualidade
| regra | esperado | obtido | resultado |
|---|---|---|---|
| customers_nao_vazia | > 0 | 91 | ✅ |
| produto_com_categoria | = 0 | 0 | ✅ |
| discontinued_0_ou_1 | = 0 | 0 | ✅ |
| orders_nao_vazia | > 0 | 830 | ✅ |
| pedido_tem_itens | = 0 | 0 | ✅ |
| envio_nao_antes_do_pedido | = 0 | 0 | ✅ |
| prazo_nao_antes_do_pedido | = 0 | 0 | ✅ |
| pedido_com_cliente | = 0 | 0 | ✅ |
| pedido_com_funcionario | = 0 | 0 | ✅ |
| pedido_com_data | = 0 | 0 | ✅ |
| frete_nao_negativo | = 0 | 0 | ✅ |
| order_details_nao_vazia | > 0 | 2155 | ✅ |
| preco_item_nao_negativo | = 0 | 0 | ✅ |
| quantidade_positiva | = 0 | 0 | ✅ |
| desconto_entre_0_e_1 | = 0 | 0 | ✅ |

### O que fazer
- Nada a corrigir nos dados. Para promover a `active`, o humano ainda precisa preencher dono/time, SLA (a base é histórica: último pedido em 1998-05-06), confirmar as colunas `restricted` e decidir se as 6 regras `origem: inferido` (desconto, quantidade, preço, frete, `discontinued`) são regras de negócio de verdade.
- Limite desta checagem: o drift compara `logicalType`, nulidade e `maxLength`; uma troca de `physicalType` dentro do mesmo tipo lógico (ex.: `real` → `numeric`) não aparece aqui.

## Bronze · 2026-12-18 · contrato v0.1.0 (draft)
**Veredito: CUMPRE** · drift: 0 · regras: 21/21 passando · completude: 6/6 tabelas iguais à origem

Bronze em `lake/bronze/northwind/`, carga de 2026-12-18 (`pipelines/bronze_load.py`), lida pelo `tools/db.ps1 -Engine duckdb` com o SQL de `tools/contract_compile.py --dialect duckdb --files`.

### Schema drift
Nenhum: 62 colunas em 6 tabelas conferem em nome e tipo (Parquet não guarda nulidade nem tamanho; a nulidade foi medida pelas regras `obrigatorias.<tabela>`, todas com 0 nulos). Chaves e FKs não existem em Parquet: a completude abaixo substitui essa parte.

### Regras de qualidade
Todas as regras portáveis passam na bronze, incluindo as `obrigatorias.<tabela>` (6). Nenhuma falha, então não há o que separar entre "só na bronze" e "herdado da origem".

### Completude (bronze × origem)
Origem contada em 2026-12-18: COUNT(*) no PostgreSQL. Bronze = `_lake.loads.rows` da carga mais recente.

| tabela | load_date | bronze | origem | resultado |
|---|---|---|---|---|
| public.categories | 2026-12-18 | 8 | 8 | conforme |
| public.customers | 2026-12-18 | 91 | 91 | conforme |
| public.employees | 2026-12-18 | 9 | 9 | conforme |
| public.order_details | 2026-12-18 | 2.155 | 2.155 | conforme |
| public.orders | 2026-12-18 | 830 | 830 | conforme |
| public.products | 2026-12-18 | 77 | 77 | conforme |

Conferência extra (barata, no DuckDB): nenhuma PK do contrato repete na bronze, então contagens iguais não escondem duplicata compensando falta.

### O que fazer
- Nada na carga. Atualidade: todas as tabelas são da carga de hoje (2026-12-18); o contrato não tem SLA.
- "Cumpre" vale só para o que o contrato `draft` promete: os PROBLEMAS CONHECIDOS do `limitations` seguem com o humano.

## Prata · 2026-12-18 · contrato v0.2.0 (draft)
**Veredito: CUMPRE** · drift: 0 · regras: 21/21 passando · completude: 6/6 tabelas iguais à bronze

Prata em `lake/silver/northwind/`, gerada por `pipelines/silver_transform.py` pelo padrão do lake (`docs/padrao-lake.md`) a partir da bronze de 2026-12-18; conferida com o contrato da origem (`--dialect duckdb --files`, `tools/db.ps1 -Engine duckdb -Layer silver`).

### Schema drift
Nenhum: 62 colunas em 6 tabelas conferem em nome e tipo com o contrato da origem (a limpeza não renomeia nem muda tipos; o fuso e os inteiros sem sinal mudam o tipo físico, não o lógico).

### Regras de qualidade
Todas as regras portáveis passam na prata, incluindo as `obrigatorias.<tabela>` (6). Nenhuma falha nova em relação à bronze.

### Completude (prata × bronze)
A prata nunca filtra linhas: comparação com `_lake.loads.rows` da bronze na mesma `load_date`.

| tabela | load_date | prata | bronze | resultado |
|---|---|---|---|---|
| public.categories | 2026-12-18 | 8 | 8 | conforme |
| public.customers | 2026-12-18 | 91 | 91 | conforme |
| public.employees | 2026-12-18 | 9 | 9 | conforme |
| public.order_details | 2026-12-18 | 2.155 | 2.155 | conforme |
| public.orders | 2026-12-18 | 830 | 830 | conforme |
| public.products | 2026-12-18 | 77 | 77 | conforme |

### O que o padrão mudou (`info`)
| tabela | valores alterados (regra do padrão) |
|---|---|
| public.order_details | `unit_price` ponto flutuante para decimal: 2.155 |
| public.orders | `freight` ponto flutuante para decimal: 830 |
| public.products | `unit_price` ponto flutuante para decimal: 77 |

### O que fazer
- Nada na transformação. Atualidade: todas as tabelas são da bronze de 2026-12-18.
- "Cumpre" vale só para o que o contrato `draft` promete: os PROBLEMAS CONHECIDOS do `limitations` seguem com o humano.

## Ouro · 2026-12-18 · contrato `northwind-ouro` v0.1.0 (draft)
**Veredito: NÃO CUMPRE** · drift: 0 · regras: 16/16 passando · tabelas ausentes: 1

Ouro em `lake/gold/northwind/`, gerado por `pipelines/gold_build.py` com as receitas **originais** de `pipelines/gold/northwind/`, conferido com `contracts/northwind/contract-gold.odcs.yaml` (`tools/db.ps1 -Engine duckdb -Layer gold`, que monta também a prata). As reconciliações são a promessa do cabeçalho de cada receita, medida contra a prata.

### Tabelas
| tabela | linhas | prata usada | consumidor |
|---|---|---|---|
| gold.churned_customers_report | 2 | `public.customers`, `public.orders` | campanha de reativação (marketing) |
| gold.employee_kpi_1997 | 9 | `public.employees`, `public.order_details`, `public.orders` | cubo OLAP de RH (fechamento do ano fiscal) |
| gold.employee_sales_performance | 9 | `public.employees`, `public.order_details`, `public.orders` | avaliação trimestral de RH |
| gold.freight_cost_by_customer | **TABELA_AUSENTE** | — | negociação com transportadoras (logística) |
| gold.product_revenue_by_category | 10 | `public.categories`, `public.order_details`, `public.products` | painel de mix de produtos (analytics) |

### Reconciliação com a prata
| tabela | regra | medido | esperado | resultado |
|---|---|---|---|---|
| gold.churned_customers_report | `cliente_listado_sem_pedido`: Nenhum cliente listado tem pedido na prata | 0 | = 0 | passa |
| gold.employee_kpi_1997 | `receita_1997_por_funcionario`: Receita de cada funcionário = vendas de 1997 na prata | 0 | = 0 | passa |
| gold.employee_sales_performance | `receita_por_funcionario`: Receita de cada funcionário = vendas dele na prata | 0 | = 0 | passa |
| gold.product_revenue_by_category | `receita_por_produto`: Receita de cada produto = vendas dele na prata | 0 | = 0 | passa |

Grão, volume e `obrigatorias.<tabela>`: passam em todas as tabelas geradas.

### Onde nasceu e o que fazer
A prata cumpre o contrato da origem (seção anterior), então cada falha abaixo nasceu na **receita**. A correção é decisão humana: o `sql-review` já descreveu cada defeito e a correção sugerida em [review.md](review.md).

- `gold.freight_cost_by_customer` não foi gerada: o `gold_build.py` barrou a receita no portão de qualidade (achado `error` do `tools/sql_rules.py`). Ver `freight_cost_by_customer.sql:9` no review.
- Ressalvas herdadas, que o ouro não corrige (do `limitations`): unit_price e freight chegam da prata em DECIMAL(18,2) (docs/padrao-lake.md, regra 11); discount continua FLOAT. Reconciliações de receita toleram arredondamento abaixo de 0,01 por linha.
