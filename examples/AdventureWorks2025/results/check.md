# Conformidade: AdventureWorks2025 · 2026-12-03 · contrato v0.1.0 (draft)
**Veredito: CUMPRE** · drift: 0 · regras: 8/8 passando

Nenhum drift: 103 colunas em 8 tabelas (tipo, nulidade e tamanho), 8 PKs, 21 `unique`, 8 relacionamentos (6 FKs declaradas + 2 `inferido` garantidos por cadeia de FKs confiáveis: SalesOrderDetail → SpecialOfferProduct → Product e SalesPerson → Employee → Person) e 30 CHECKs (faixas e `enum`) conferem. Todas as FKs envolvidas estão habilitadas e confiáveis (`is_not_trusted = 0`).

## Regras de qualidade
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

## Antes de promover para `active` (decisão do humano)
- Dono/time, suporte e SLA não preenchidos. Os dados vão até 2025-06-29 (última `ModifiedDate` 2025-07-06): sem carga há ~17 meses, então qualquer SLA de atualização seria violado hoje.
- Confirmar as colunas `restricted` (nomes e XML de Person, dados de cartão e conta em SalesOrderHeader, metas e comissão de SalesPerson).
- Confirmar a tolerância de 0,0001 da regra `soh_subtotal_igual_soma_itens` (695 pedidos diferem até 0,00005 por arredondamento money × numeric).
