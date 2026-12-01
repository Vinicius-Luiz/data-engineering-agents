# ROUTE: pedido → skills

Escolha a linha que mais se parece com o pedido e siga a sequência. Pule um passo quando ele não se aplica (ex.: sem acesso a banco, pule `db-*`). Cada skill diz o que entrega para a próxima.

| Pedido do usuário | Sequência |
|---|---|
| "Revise este SQL / esta pasta de queries" | `sql-review` (usa `db-explore-schema` se o banco de origem estiver acessível) |
| "Entenda / documente o banco X" | `db-connect` → `db-explore-schema` |
| "Por que esta query está lenta?" | `db-connect` → `sql-explain-plan` → `sql-suggest-fix` |
| "Quais queries pesam mais no banco?" | `db-connect` → `db-monitor-queries` |
| "Auditoria completa do banco X" | ver **Fluxo de auditoria** abaixo |
| "Revise o SQL destes notebooks" | `notebook-sql-extract` → `sql-review` |
| "Mudei uma skill, ela piorou?" | `eval-skills` |

## Fluxo de auditoria (ciclo)

```
1. CONHECER    db-connect → db-explore-schema        (ER, chaves, constraints, índices)
2. ANALISAR    sql-review + sql-explain-plan          (queries do usuário, com o schema real)
3. MONITORAR   db-monitor-queries                     (o que de fato pesa em produção)
4. AJUSTAR     sql-suggest-fix                        (só para o que 2 e 3 provaram)
               └─ volta ao passo 3 depois que o humano aplicar, para medir o efeito
```

Entre os passos, passe adiante só o essencial: as notas de schema ficam em `.agent-notes/`, e os achados no formato de saída do `sql-review`.

## Quando nenhuma linha serve

Responda com o seu conhecimento geral, respeitando as regras do `AGENTS.md`. Se o pedido vai se repetir, sugira ao usuário criar uma skill.
