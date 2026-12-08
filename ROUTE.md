# ROUTE: pedido → skills

Escolha a linha que mais se parece com o pedido e siga a sequência. Pule um passo quando ele não se aplica (ex.: sem acesso a banco, pule `db-*`). Cada skill diz o que entrega para a próxima.

## SQL reviewer: "esta query está certa?"

| Pedido do usuário | Sequência |
|---|---|
| "Revise este SQL / esta pasta de queries" | `sql-review` (usa `db-explore-schema` e o contrato, se existirem) |
| "Entenda / documente o banco X" | `db-connect` → `db-explore-schema` |
| "Por que esta query está lenta?" | `db-connect` → `sql-explain-plan` → `sql-suggest-fix` |
| "Quais queries pesam mais no banco?" | `db-connect` → `db-monitor-queries` |
| "Auditoria completa do banco X" | ver **Fluxo de auditoria** abaixo |

## Contratos de dados (ODCS): "este dado cumpre o que promete?"

| Pedido do usuário | Sequência |
|---|---|
| "Crie / gere o contrato do banco X (ou destas tabelas)" | `db-connect` → `db-explore-schema` → `contract-generate` |
| "O banco X cumpre o contrato?" / "valide o contrato" | `db-connect` → `contract-check` |
| "O check falhou: por quê? desde quando? quem sofre?" / "decida os problemas conhecidos" | `contract-check` (se ainda não rodou) → `contract-triage` |
| "Mudei o contrato (ou o schema vai mudar): quebra alguém?" | `contract-diff` |
| "O schema do banco mudou, atualize o contrato" | `contract-check` → `contract-generate` (rascunho novo) → `contract-diff` (atual × rascunho) |
| "Posso promover o contrato para active?" | `contract-check` (precisa CUMPRIR) + o humano preenche dono, SLA e decide os PROBLEMAS CONHECIDOS do `limitations` |

Regra: o agente **nunca** muda `status` para `active` sozinho. Contrato é uma promessa que o humano assina.

## Analista: "o que os dados dizem?"

| Pedido do usuário | Sequência |
|---|---|
| Pergunta de negócio sobre os dados ("quantos funcionários temos hoje?", "salário médio de Sales") | `contract-ask` (precisa do contrato do banco; sem contrato, `contract-generate` antes) |

## Avaliação

| Pedido do usuário | Sequência |
|---|---|
| "Mudei uma skill, ela piorou?" | `eval-skills` (casos em `evals/<skill>/`) |

## Fluxo de auditoria (ciclo)

```
1. CONHECER    db-connect → db-explore-schema        (ER, chaves, constraints, índices)
2. ANALISAR    sql-review + sql-explain-plan          (queries do usuário, com o schema real e o contrato)
3. MONITORAR   db-monitor-queries                     (o que de fato pesa no banco)
4. AJUSTAR     sql-suggest-fix                        (só para o que 2 e 3 provaram)
               └─ volta ao passo 3 depois que o humano aplicar, para medir o efeito
```

Entre os passos, passe adiante só o essencial: as notas de schema ficam em `.agent-notes/`, e os achados no formato de saída do `sql-review`.

## Quando nenhuma linha serve

Responda com o seu conhecimento geral, respeitando as regras do `AGENTS.md`. Se o pedido vai se repetir, sugira ao usuário criar uma skill.
