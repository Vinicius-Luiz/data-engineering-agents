# Conformidade: northwind · 2026-12-03 · contrato v0.1.0 (draft)
**Veredito: CUMPRE** · drift: 0 · regras: 15/15 passando

Nenhum drift: 62 colunas (6 tabelas), 6 chaves primárias e 6 relacionamentos conferem com o banco (PostgreSQL 16, `public`). As FKs `orders.ship_via → shippers` e `products.supplier_id → suppliers` existem no banco e já estão citadas na `description` (tabelas-pai fora do contrato). O contrato não declara faixas nem `enum` vindos de CHECK (o banco não tem CHECK nessas tabelas).

## Regras de qualidade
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

## O que fazer
- Nada a corrigir nos dados. Para promover a `active`, o humano ainda precisa preencher dono/time, SLA (a base é histórica: último pedido em 1998-05-06), confirmar as colunas `restricted` e decidir se as 6 regras `origem: inferido` (desconto, quantidade, preço, frete, `discontinued`) são regras de negócio de verdade.
- Limite desta checagem: o drift compara `logicalType`, nulidade e `maxLength`; uma troca de `physicalType` dentro do mesmo tipo lógico (ex.: `real` → `numeric`) não aparece aqui.
