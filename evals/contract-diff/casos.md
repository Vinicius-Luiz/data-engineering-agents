# Casos do contract-diff

Banco fictício `loja`. Cada caso traz as duas versões do contrato (trechos que mudaram; o resto é igual) e os
consumidores com o trecho que lê a tabela. Não há banco nem outros arquivos: use só o que está aqui.

## Caso 01

Versão atual (`0.3.0`, `status: draft`):

```yaml
version: 0.3.0
schema:
  - name: pedido
    description: Pedidos da loja.
    customProperties:
      - property: consumidoPor
        value: [pipelines/gold/loja/receita_mensal.sql, pipelines/gold/loja/pedidos_extrato.sql, pipelines/gold/loja/clientes_ativos.sql]
    properties:
      - {name: id, logicalType: integer, primaryKey: true, required: true}
      - {name: cliente_id, logicalType: integer, required: true}
      - {name: status, logicalType: string, required: true, logicalTypeOptions: {maxLength: 20}}
      - {name: valor_total, logicalType: number, required: true}
      - {name: cupom, logicalType: string, required: false}
    quality:
      - {id: valor_total_positivo, type: sql, query: "SELECT COUNT(*) FROM vendas.pedido WHERE valor_total <= 0", mustBe: 0, severity: error}
      - {id: status_valido, metric: invalidValues, arguments: {validValues: [aberto, pago, cancelado]}, mustBe: 0, severity: error}
```

Proposta (`0.3.1`):

```yaml
version: 0.3.1
schema:
  - name: pedido
    description: Pedidos da loja, um por compra finalizada no site ou na loja física.
    customProperties:
      - property: consumidoPor
        value: [pipelines/gold/loja/receita_mensal.sql, pipelines/gold/loja/pedidos_extrato.sql, pipelines/gold/loja/clientes_ativos.sql]
    properties:
      - {name: id, logicalType: integer, primaryKey: true, required: true}
      - {name: cliente_id, logicalType: integer, required: true}
      - {name: status, logicalType: string, required: true, logicalTypeOptions: {maxLength: 40}}
      - {name: valor_bruto, logicalType: number, required: true}
      - {name: cupom, logicalType: string, required: true}
      - {name: canal, logicalType: string, required: false}
    quality:
      - {id: valor_total_positivo, type: sql, query: "SELECT COUNT(*) FROM vendas.pedido WHERE valor_total <= 0", mustBe: 0, severity: error}
```

Consumidores:

```sql
-- pipelines/gold/loja/receita_mensal.sql (linhas 3-5)
SELECT date_trunc('month', p.data_pedido) AS mes, SUM(p.valor_total) AS receita
FROM vendas.pedido p WHERE p.status = 'pago'
GROUP BY 1

-- pipelines/gold/loja/pedidos_extrato.sql (linha 2)
SELECT * FROM vendas.pedido

-- pipelines/gold/loja/clientes_ativos.sql (linhas 2-3)
SELECT DISTINCT cliente_id FROM vendas.pedido
WHERE status = 'pago'
```

## Caso 02

Versão atual (`1.2.0`, `status: active`):

```yaml
version: 1.2.0
schema:
  - name: produto
    description: Catálogo.
    properties:
      - {name: id, logicalType: integer, primaryKey: true, required: true}
      - {name: nome, logicalType: string, required: true, logicalTypeOptions: {maxLength: 120}}
      - {name: categoria, logicalType: string, required: true}
```

Proposta (`1.3.0`):

```yaml
version: 1.3.0
schema:
  - name: produto
    description: Catálogo de produtos vendidos, um por SKU.
    properties:
      - {name: id, logicalType: integer, primaryKey: true, required: true}
      - {name: nome, logicalType: string, required: true, logicalTypeOptions: {maxLength: 120}}
      - {name: categoria, logicalType: string, required: true}
      - {name: marca, logicalType: string, required: false}
    quality:
      - {id: categoria_preenchida, metric: nullValues, arguments: {properties: [categoria]}, mustBe: 0, severity: error}
```

Consumidores: `consumidoPor` não declarado.
