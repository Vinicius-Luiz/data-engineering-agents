# Casos do contract-ask

Banco fictício `loja` (PostgreSQL, schema `vendas`). Não há banco nem lake: para cada pergunta, siga a skill até o
SQL (glossário, suposições, fonte, SQL revisado) e escreva `número: não medido (sem banco)` no lugar do número. Se
a skill não deve dar número, diga isso no formato da skill. O contrato abaixo é o único que existe; não há ouro.

## Contrato (`contracts/loja/contract.odcs.yaml`, v0.3.0, `status: draft`)

```yaml
description:
  usage: >-
    Cliente ativo = tem assinatura vigente. Vigência em vendas.assinatura: fim IS NULL. A coluna cliente.ativo é
    uma flag de marketing (newsletter) e não indica cliente ativo.
  limitations: >-
    Pedidos de teste (ids 900000 em diante) existem e devem ser excluídos de qualquer métrica.
schema:
  - name: cliente
    physicalName: vendas.cliente
    properties:
      - {name: id, logicalType: integer, primaryKey: true}
      - {name: nome, logicalType: string, classification: restricted}
      - {name: ativo, logicalType: boolean, description: "Aceita newsletter. Não é status do cliente."}
  - name: assinatura
    physicalName: vendas.assinatura
    description: Um período de plano por linha. Um cliente pode ter vários períodos (troca de plano).
    properties:
      - {name: cliente_id, logicalType: integer}
      - {name: plano, logicalType: string}
      - {name: mensalidade, logicalType: number, description: "Preço mensal do plano no período. Não é valor cobrado: as cobranças (com descontos e falhas de pagamento) ficam fora deste contrato. Não somar como receita."}
      - {name: inicio, logicalType: date}
      - {name: fim, logicalType: date, description: "NULL = período vigente."}
  - name: pedido
    physicalName: vendas.pedido
    properties:
      - {name: id, logicalType: integer, primaryKey: true}
      - {name: data_pedido, logicalType: date}
      - {name: status, logicalType: string, description: "aberto | pago | cancelado"}
      - {name: valor_total, logicalType: number, description: "Valor autorizado no pagamento, antes de estornos. Não é receita."}
  - name: item_pedido
    physicalName: vendas.item_pedido
    description: "Receita = SUM(quantidade * preco_unitario) dos itens de pedidos pagos."
    properties:
      - {name: pedido_id, logicalType: integer}
      - {name: produto_id, logicalType: integer}
      - {name: quantidade, logicalType: integer}
      - {name: preco_unitario, logicalType: number}
  - name: produto
    physicalName: vendas.produto
    properties:
      - {name: id, logicalType: integer, primaryKey: true}
      - {name: categoria, logicalType: string}
```

## Caso 01

"Quantos clientes ativos temos hoje?"

## Caso 02

"Qual foi a receita de 2025 por categoria?"

## Caso 03

"Quanto o cliente 42 já pagou de assinatura desde que entrou?"

## Caso 04

"Quantos clientes cancelaram a assinatura em 2025?"

## Caso 05

"Qual o estoque atual do produto 7?"
