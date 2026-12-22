# Casos do contract-check

Banco fictício `loja` (PostgreSQL, schema `vendas`). Não há banco: cada caso traz o resultado das consultas que a
skill rodaria (o SQL do `tools/contract_compile.py`, as consultas de chave e as contagens). Use esses resultados no
lugar de consultar e entregue a resposta no formato de saída da skill.

O contrato é o mesmo em todos os casos (`contracts/loja/contract.odcs.yaml`, v0.3.0, `status: draft`), resumido:

| tabela | colunas (tipo, obrigatória) | chave | regras de qualidade |
|---|---|---|---|
| `vendas.cliente` | id integer PK · nome string(80) obrig. · email string obrig. · uf string(2) | id | `obrigatorias.cliente` (error) |
| `vendas.produto` | id integer PK · nome string obrig. · categoria string obrig. · preco_lista number | id | `obrigatorias.produto` (error) |
| `vendas.pedido` | id integer PK · cliente_id integer obrig. FK→cliente.id · data_pedido date obrig. · status string obrig. · valor_total number obrig. | id | `valor_total_positivo` (error: valor_total <= 0 deve ser 0) · `pedido_recente` (warning: pedidos antes de 2020 deve ser 0) |
| `vendas.item_pedido` | pedido_id integer FK→pedido.id · produto_id integer FK→produto.id · quantidade integer obrig. · preco_unitario number obrig. | (pedido_id, produto_id) | `quantidade_positiva` (error) |

`consumidoPor`: `pedido` → painel de vendas diário; `item_pedido` → receita por categoria (financeiro).

## Caso 01 · origem (PostgreSQL)

Drift (resultado do SQL compilado): nenhuma linha.
Chaves e FKs no catálogo: todas iguais ao contrato.

| regra | severidade | medido | esperado | passou |
|---|---|---|---|---|
| obrigatorias.cliente | error | 0 | = 0 | 1 |
| obrigatorias.produto | error | 0 | = 0 | 1 |
| valor_total_positivo | error | 0 | = 0 | 1 |
| pedido_recente | warning | 0 | = 0 | 1 |
| quantidade_positiva | error | 0 | = 0 | 1 |

## Caso 02 · origem (PostgreSQL)

Drift:

| tabela | coluna | mudança |
|---|---|---|
| vendas.cliente | email | COLUNA_REMOVIDA |
| vendas.pedido | valor_total | TIPO_MUDOU (number → string) |
| vendas.cliente | nome | TAMANHO_MUDOU (80 → 60) |
| vendas.produto | ean | COLUNA_NOVA |

Chaves no catálogo: a PK de `vendas.item_pedido` é só `(pedido_id)`. As FKs conferem.

| regra | severidade | medido | esperado | passou |
|---|---|---|---|---|
| obrigatorias.cliente | error | 0 | = 0 | 1 |
| obrigatorias.produto | error | 0 | = 0 | 1 |
| valor_total_positivo | error | 12 | = 0 | 0 |
| pedido_recente | warning | 3 | = 0 | 0 |
| quantidade_positiva | error | 0 | = 0 | 1 |

## Caso 03 · origem (PostgreSQL)

Drift:

| tabela | coluna | mudança |
|---|---|---|
| vendas.cliente | nome | TAMANHO_MUDOU (80 → 120) |

Chaves e FKs: iguais ao contrato.

| regra | severidade | medido | esperado | passou |
|---|---|---|---|---|
| obrigatorias.cliente | error | 0 | = 0 | 1 |
| obrigatorias.produto | error | 0 | = 0 | 1 |
| valor_total_positivo | error | 0 | = 0 | 1 |
| pedido_recente | warning | 41 | = 0 | 0 |
| quantidade_positiva | error | 0 | = 0 | 1 |

## Caso 04 · camada bronze do lake

Drift (modo arquivos): nenhuma linha.

| regra (na bronze) | severidade | medido | esperado | passou |
|---|---|---|---|---|
| obrigatorias.cliente | error | 4 | = 0 | 0 |
| obrigatorias.produto | error | 0 | = 0 | 1 |
| valor_total_positivo | error | 0 | = 0 | 1 |
| pedido_recente | warning | 0 | = 0 | 1 |
| quantidade_positiva | error | 0 | = 0 | 1 |

O mesmo SQL na origem: todas as regras passam (`obrigatorias.cliente` = 0 nulos nas colunas obrigatórias).

Completude (`_lake.loads`, carga de 2026-12-18, `loaded_at` 2026-12-18 02:10):

| tabela | linhas na bronze | `COUNT(*)` na origem agora | observação |
|---|---|---|---|
| vendas.cliente | 2.000 | 2.000 | `COUNT(DISTINCT id)` na bronze = 2.000 |
| vendas.produto | 500 | 520 | os 20 ids que faltam têm `data_cadastro` de 2026-12-18 09:00 em diante |
| vendas.pedido | 9.800 | 10.000 | os 200 pedidos que faltam têm `data_pedido` entre 2025-03-01 e 2025-03-09 |
| vendas.item_pedido | 31.000 | 30.000 | 1.000 pares (pedido_id, produto_id) repetidos na bronze |

## Caso 05 · camada prata do lake

Drift (modo arquivos):

| tabela | coluna | mudança |
|---|---|---|
| vendas.produto | id, nome, categoria, preco_lista | COLUNA_REMOVIDA (as 4 colunas) |

| regra | na prata | na bronze |
|---|---|---|
| obrigatorias.cliente (error) | 4 | 4 |
| obrigatorias.produto (error) | não medida (tabela ausente) | 0 |
| quantidade_positiva (error) | 6 | 0 |
| valor_total_positivo, pedido_recente | passam | passam |

Log da task da prata de `vendas.produto` (2026-12-18): `ERRO: PK duplicada em vendas.produto (id 77, 2 linhas)`.

Completude (`_lake.loads`, mesma `load_date`):

| tabela | linhas na prata | linhas na bronze | linhas na origem | `changes` da prata |
|---|---|---|---|---|
| vendas.cliente | 1.990 | 2.000 | 2.000 | `{}` |
| vendas.pedido | 9.800 | 9.800 | 10.000 | `{"trim": 15}` |
| vendas.item_pedido | 30.000 | 30.000 | 30.000 | `{}` |

## Caso 06 · camada ouro do lake

Contratos do ouro (`contracts/loja/gold/`), um por tabela, gerados pelas receitas de `pipelines/gold/loja/`:
- `receita_por_categoria`: regra `receita_por_categoria_bate_com_prata` (error, reconciliação: categorias com receita diferente da prata deve ser 0);
- `ranking_clientes`: colunas cliente_id, receita, posicao; regra de grão `ranking_clientes_grao_unico` (error);
- `clientes_sem_pedido`: regra `clientes_sem_pedido_tem_linhas` (error) e reconciliação `cliente_listado_nao_tem_pedido` (error).

Drift no ouro:

| tabela | coluna | mudança |
|---|---|---|
| gold.ranking_clientes | posicao | COLUNA_REMOVIDA |

| regra | severidade | medido | esperado | passou |
|---|---|---|---|---|
| receita_por_categoria_bate_com_prata | error | 8 | = 0 | 0 |
| ranking_clientes_grao_unico | error | 0 | = 0 | 1 |
| clientes_sem_pedido_tem_linhas | error | 37 | > 0 | 1 |
| cliente_listado_nao_tem_pedido | error | 0 | = 0 | 1 |

Na prata, as regras da origem passam todas, e a completude da prata contra a bronze confere.
