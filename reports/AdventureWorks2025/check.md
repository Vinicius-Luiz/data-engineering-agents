# Conformidade: AdventureWorks2025

Gerado pelo `contract-check`. Uma seção por camada, da origem ao ouro; cada uma é conferida contra o seu contrato e contra a camada anterior. Descartável: rodar o agente de novo reescreve este arquivo.

| camada | contrato | veredito |
|---|---|---|
| origem (banco) | [contract.odcs.yaml](../../contracts/AdventureWorks2025/contract.odcs.yaml) | CUMPRE |
| bronze (`lake/bronze`) | o mesmo | CUMPRE |
| prata (`lake/silver`) | o mesmo | CUMPRE |
| ouro (`lake/gold`) | [contract-gold.odcs.yaml](../../contracts/AdventureWorks2025/contract-gold.odcs.yaml) | NÃO CUMPRE |

## Origem · 2026-12-03 · contrato v0.1.0 (draft)
**Veredito: CUMPRE** · drift: 0 · regras: 8/8 passando

Nenhum drift: 103 colunas em 8 tabelas (tipo, nulidade e tamanho), 8 PKs, 21 `unique`, 8 relacionamentos (6 FKs declaradas + 2 `inferido` garantidos por cadeia de FKs confiáveis: SalesOrderDetail → SpecialOfferProduct → Product e SalesPerson → Employee → Person) e 30 CHECKs (faixas e `enum`) conferem. Todas as FKs envolvidas estão habilitadas e confiáveis (`is_not_trusted = 0`).

### Regras de qualidade
| regra | severidade | esperado | obtido | resultado |
|---|---|---|---|---|
| soh_volume | error | > 0 | 31.465 | ✅ |
| soh_subtotal_igual_soma_itens | error | = 0 | 0 | ✅ |
| soh_pedido_tem_itens | warning | = 0 | 0 | ✅ |
| soh_flag_online_coerente_com_vendedor | warning | = 0 | 0 | ✅ |
| soh_status_dominio_documentado | warning | = 0 | 0 | ✅ |
| soh_territorio_preenchido | error | = 0 | 0 | ✅ |
| sod_volume | error | > 0 | 121.317 | ✅ |
| produto_vendido_tem_subcategoria | warning | = 0 | 0 | ✅ |

SQL gerado por `tools/contract_compile.py` (dialeto `tsql`) e executado via `tools/db.ps1`; chaves, FKs e CHECKs conferidos pelo catálogo.

### Antes de promover para `active` (decisão do humano)
- Dono/time, suporte e SLA não preenchidos. Os dados vão até 2025-06-29 (última `ModifiedDate` 2025-07-06): sem carga há ~17 meses, então qualquer SLA de atualização seria violado hoje.
- Confirmar as colunas `restricted` (nomes e XML de Person, dados de cartão e conta em SalesOrderHeader, metas e comissão de SalesPerson).
- Confirmar a tolerância de 0,0001 da regra `soh_subtotal_igual_soma_itens` (695 pedidos diferem até 0,00005 por arredondamento money × numeric).

## Bronze · 2026-12-18 · contrato v0.1.0 (draft)
**Veredito: CUMPRE** · drift: 0 · regras: 16/16 passando · completude: 8/8 tabelas iguais à origem

Bronze em `lake/bronze/AdventureWorks2025/`, carga de 2026-12-18 (`pipelines/bronze_load.py`), lida pelo `tools/db.ps1 -Engine duckdb` com o SQL de `tools/contract_compile.py --dialect duckdb --files`.

### Schema drift
Nenhum: 103 colunas em 8 tabelas conferem em nome e tipo (Parquet não guarda nulidade nem tamanho; a nulidade foi medida pelas regras `obrigatorias.<tabela>`, todas com 0 nulos). Chaves e FKs não existem em Parquet: a completude abaixo substitui essa parte.

### Regras de qualidade
Todas as regras portáveis passam na bronze, incluindo as `obrigatorias.<tabela>` (8). Nenhuma falha, então não há o que separar entre "só na bronze" e "herdado da origem".

### Completude (bronze × origem)
Origem contada em 2026-12-18: COUNT(*) no SQL Server. Bronze = `_lake.loads.rows` da carga mais recente.

| tabela | load_date | bronze | origem | resultado |
|---|---|---|---|---|
| Person.Person | 2026-12-18 | 19.972 | 19.972 | conforme |
| Production.Product | 2026-12-18 | 504 | 504 | conforme |
| Production.ProductCategory | 2026-12-18 | 4 | 4 | conforme |
| Production.ProductSubcategory | 2026-12-18 | 37 | 37 | conforme |
| Sales.SalesOrderDetail | 2026-12-18 | 121.317 | 121.317 | conforme |
| Sales.SalesOrderHeader | 2026-12-18 | 31.465 | 31.465 | conforme |
| Sales.SalesPerson | 2026-12-18 | 17 | 17 | conforme |
| Sales.SalesTerritory | 2026-12-18 | 10 | 10 | conforme |

Conferência extra (barata, no DuckDB): nenhuma PK do contrato repete na bronze, então contagens iguais não escondem duplicata compensando falta.

### O que fazer
- Nada na carga. Atualidade: todas as tabelas são da carga de hoje (2026-12-18); o contrato não tem SLA.
- "Cumpre" vale só para o que o contrato `draft` promete: os PROBLEMAS CONHECIDOS do `limitations` seguem com o humano.

## Prata · 2026-12-18 · contrato v0.1.0 (draft)
**Veredito: CUMPRE** · drift: 0 · regras: 16/16 passando · completude: 8/8 tabelas iguais à bronze

Prata em `lake/silver/AdventureWorks2025/`, gerada por `pipelines/silver_transform.py` pelo padrão do lake (`docs/padrao-lake.md`) a partir da bronze de 2026-12-18; conferida com o contrato da origem (`--dialect duckdb --files`, `tools/db.ps1 -Engine duckdb -Layer silver`).

### Schema drift
Nenhum: 103 colunas em 8 tabelas conferem em nome e tipo com o contrato da origem (a limpeza não renomeia nem muda tipos; o fuso e os inteiros sem sinal mudam o tipo físico, não o lógico).

### Regras de qualidade
Todas as regras portáveis passam na prata, incluindo as `obrigatorias.<tabela>` (8). Nenhuma falha nova em relação à bronze.

### Completude (prata × bronze)
A prata nunca filtra linhas: comparação com `_lake.loads.rows` da bronze na mesma `load_date`.

| tabela | load_date | prata | bronze | resultado |
|---|---|---|---|---|
| Person.Person | 2026-12-18 | 19.972 | 19.972 | conforme |
| Production.ProductCategory | 2026-12-18 | 4 | 4 | conforme |
| Production.ProductSubcategory | 2026-12-18 | 37 | 37 | conforme |
| Production.Product | 2026-12-18 | 504 | 504 | conforme |
| Sales.SalesOrderDetail | 2026-12-18 | 121.317 | 121.317 | conforme |
| Sales.SalesOrderHeader | 2026-12-18 | 31.465 | 31.465 | conforme |
| Sales.SalesPerson | 2026-12-18 | 17 | 17 | conforme |
| Sales.SalesTerritory | 2026-12-18 | 10 | 10 | conforme |

### O que o padrão mudou (`info`)
| tabela | valores alterados (regra do padrão) |
|---|---|
| Production.Product | `SizeUnitMeasureCode` espacos nas pontas: 176; `WeightUnitMeasureCode` espacos nas pontas: 205; `ProductLine` espacos nas pontas: 278; `Class` espacos nas pontas: 247; `Style` espacos nas pontas: 211 |

### O que fazer
- Nada na transformação. Atualidade: todas as tabelas são da bronze de 2026-12-18.
- "Cumpre" vale só para o que o contrato `draft` promete: os PROBLEMAS CONHECIDOS do `limitations` seguem com o humano.

## Ouro · 2026-12-18 · contrato `adventureworks2025-ouro` v0.1.0 (draft)
**Veredito: NÃO CUMPRE** · drift: 0 · regras: 14/16 passando · tabelas ausentes: 1

Ouro em `lake/gold/AdventureWorks2025/`, gerado por `pipelines/gold_build.py` com as receitas **originais** de `pipelines/gold/AdventureWorks2025/`, conferido com `contracts/AdventureWorks2025/contract-gold.odcs.yaml` (`tools/db.ps1 -Engine duckdb -Layer gold`, que monta também a prata). As reconciliações são a promessa do cabeçalho de cada receita, medida contra a prata.

### Tabelas
| tabela | linhas | prata usada | consumidor |
|---|---|---|---|
| gold.product_hierarchy_revenue | 35 | `Production.Product`, `Production.ProductCategory`, `Production.ProductSubcategory`, `Sales.SalesOrderDetail` | análise de portfólio (descontinuação de linhas) |
| gold.product_revenue_by_category | 10 | `Production.Product`, `Production.ProductCategory`, `Production.ProductSubcategory`, `Sales.SalesOrderDetail` | painel de mix de produtos (diretoria de operações) |
| gold.salesperson_annual_kpi | 14 | `Person.Person`, `Sales.SalesOrderHeader`, `Sales.SalesPerson`, `Sales.SalesTerritory` | dashboard executivo de Sales Performance |
| gold.salesperson_orders_report | **TABELA_AUSENTE** | — | acompanhamento semanal de metas (comercial) |
| gold.territory_sales_summary | 10 | `Sales.SalesOrderHeader`, `Sales.SalesTerritory` | relatório regional trimestral (CFO) |

### Reconciliação com a prata
| tabela | regra | medido | esperado | resultado |
|---|---|---|---|---|
| gold.product_hierarchy_revenue | `receita_por_subcategoria`: Receita de cada subcategoria = LineTotal dos seus produtos na prata | 0 | = 0 | passa |
| gold.product_revenue_by_category | `receita_por_produto`: Receita de cada produto = LineTotal na prata | 0 | = 0 | passa |
| gold.salesperson_annual_kpi | `receita_2023_sem_imposto_e_frete`: Receita de cada vendedor = SubTotal dos pedidos de 2023 na prata | 14 | = 0 | **FALHA** |
| gold.territory_sales_summary | `receita_sem_imposto_e_frete`: Receita de cada território = SubTotal dos pedidos na prata | 10 | = 0 | **FALHA** |

Grão, volume e `obrigatorias.<tabela>`: passam em todas as tabelas geradas.

### Onde nasceu e o que fazer
A prata cumpre o contrato da origem (seção anterior), então cada falha abaixo nasceu na **receita**. A correção é decisão humana: o `sql-review` já descreveu cada defeito e a correção sugerida em [review.md](review.md).

- `gold.salesperson_orders_report` não foi gerada: o `gold_build.py` barrou a receita no portão de qualidade (achado `error` do `tools/sql_rules.py`). Ver `salesperson_orders_report.sql:10` no review.
- `receita_2023_sem_imposto_e_frete` (medido 14): ver `salesperson_annual_kpi.sql:8` no review.
- `receita_sem_imposto_e_frete` (medido 10): ver `territory_sales_summary.sql:8` no review.
- Ressalvas herdadas, que o ouro não corrige (do `limitations`): Receita = SubTotal (ou LineTotal nos itens); TotalDue inclui imposto e frete (coluna calculada na origem). Os dados terminam em 2025-06-29.
