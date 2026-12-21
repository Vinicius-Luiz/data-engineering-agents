# ROUTE: pedido → skills

Escolha a linha que mais se parece com o pedido e siga a sequência. Pule um passo quando ele não se aplica (ex.: sem acesso a banco, pule `db-*`). Cada skill diz o que entrega para a próxima.

## SQL reviewer: "esta query está certa?"

| Pedido do usuário | Sequência |
|---|---|
| "Revise este SQL / esta pasta de queries" | `sql-review` (usa `db-explore-schema` e o contrato, se existirem) |
| "Entenda / documente o banco X" | `db-connect` → `db-explore-schema` |
| "Por que esta query está lenta?" | `db-connect` → `sql-explain-plan` → `sql-suggest-fix` |
| "Esta receita do ouro está lenta ou devolve números inflados?" | `sql-explain-plan` (DuckDB sobre a prata) → `sql-suggest-fix` |
| "Quais queries pesam mais no banco?" | `db-connect` → `db-monitor-queries` |
| "Auditoria completa do banco X" | ver **Fluxo de auditoria** abaixo |

## Contratos de dados (ODCS): "este dado cumpre o que promete?"

| Pedido do usuário | Sequência |
|---|---|
| "Crie / gere o contrato do banco X (ou destas tabelas)" | `db-connect` → `db-explore-schema` → `contract-generate` |
| "O banco X cumpre o contrato?" / "valide o contrato" | `db-connect` → `contract-check` |
| "A bronze / a prata / o ouro do lake cumpre o contrato?" / "a carga trouxe tudo?" | `contract-check` (seção Camadas do lake) → `contract-triage` se falhar |
| "O check falhou: por quê? desde quando? quem sofre?" / "decida os problemas conhecidos" | `contract-check` (se ainda não rodou) → `contract-triage` |
| "Mudei o contrato (ou o schema vai mudar): quebra alguém?" | `contract-diff` |
| "O schema do banco mudou, atualize o contrato" | `contract-check` → `contract-generate` (rascunho novo) → `contract-diff` (atual × rascunho) |
| "Posso promover o contrato para active?" | `contract-check` (precisa CUMPRIR) + o humano preenche dono, SLA e decide os PROBLEMAS CONHECIDOS do `limitations` |

Regra: o agente **nunca** muda `status` para `active` sozinho. Contrato é uma promessa que o humano assina.

## Analista: "o que os dados dizem?"

| Pedido do usuário | Sequência |
|---|---|
| Pergunta de negócio sobre os dados ("quantos funcionários temos hoje?", "salário médio de Sales") | `contract-ask` (começa pelo `contracts/INDEX.md` e abre só o contrato da tabela que responde; sem contrato, `contract-generate` antes) |

## Lake local: bronze → prata → ouro

O lake é a plataforma (`pipelines/`), não um agente: os jobs Python carregam as camadas, e os agentes revisam, prometem, conferem e respondem.

| Pedido do usuário | Sequência |
|---|---|
| "Crie uma tabela de ouro a partir desta query" | a query entra como está em `pipelines/gold/<banco>/<tabela>.sql` → `sql-review` (a correção só entra com aprovação humana) → `pipelines/gold_build.py` (recusa achado `error`) → `contract-generate` (seção Camada ouro) → `contract-check` (camada ouro) |
| "Mude a limpeza da prata" / "o padrão do lake está certo?" | o humano aprova a mudança em `docs/padrao-lake.md` antes; depois, `pipelines/silver_transform.py` e `contract-check` (camada prata) |
| "Crie a DAG do banco X" / "revise esta DAG" | copie o formato de `pipelines/dags/db_employees.py` → `dag-review` |
| "O portão da DAG bloqueou" | `contract-triage` (a falha está no log da task `portao_<camada>`) |

### Quem faz o quê (sem duplicidade)

| Agente | Faz | Não faz |
|---|---|---|
| `sql-review` | revisa a lógica das receitas do ouro e de queries avulsas, e sugere a correção | não confere dados carregados nem aplica a correção (decisão humana) |
| `contract-generate` | escreve a promessa: o contrato da origem e o do ouro (grão, regras, reconciliação com a prata) | não revisa SQL nem roda checks |
| `contract-check` | mede se cada camada cumpre o seu contrato e onde a falha nasceu (origem, bronze, prata ou receita) | não explica a causa nem corrige |
| `contract-triage` | explica a falha: desde quando, por quê, quem sofre e o próximo passo do humano | não corrige dado, receita nem contrato |
| `contract-diff` | diz se uma mudança de contrato quebra consumidores | não gera contrato |
| `contract-ask` | responde perguntas de negócio, preferindo o ouro, com prova independente | não cria tabelas nem muda receitas |
| `dag-review` | confere se uma DAG segue o formato do lake (camadas mapeadas, portões, idempotência) | não confere dados (isso é o portão) nem revisa o SQL das receitas (`sql-review`) |

O padrão de limpeza (`docs/padrao-lake.md`) não é de nenhum agente: o agente propõe com evidência, o humano aprova, o job aplica.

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
