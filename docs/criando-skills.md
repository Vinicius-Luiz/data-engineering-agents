# Criando uma skill (ou um agente novo)

Neste projeto, um "agente" é um conjunto de skills mais uma linha no `ROUTE.md`. Um novo agente (DAG reviewer, schema drift, cost optimizer...) normalmente reaproveita as skills `db-*` e acrescenta 1 a 3 skills próprias.

## 1. Decida se é skill, código ou nada

| Situação | Faça |
|---|---|
| Exige julgamento, contexto ou linguagem natural | **Skill** (`.md`) |
| É objetivo e se repete igual (parse, regra fixa, cálculo) | **Código** em `tools/`, chamado pela skill |
| Acontece uma vez | Nada: peça direto à IA |
| Precisa ser garantido mesmo se o LLM errar (segurança, limites) | **Código** (como `tools/db.ps1`) |

## 2. Crie a pasta e o `SKILL.md`

```
.claude/skills/<nome-curto>/SKILL.md
```

Use nomes com prefixo por área: `db-*` para banco, `sql-*` para SQL, `dag-*` para DAGs. Modelo:

```markdown
---
name: <nome-curto>
description: <o que faz> + <quando usar>. Uma frase. É só isto que o LLM vê antes de decidir carregar a skill.
---

# <nome-curto>

<1 a 2 frases: o objetivo e o limite (o que a skill NÃO faz).>

## Passos
1. ... (comandos exatos, com os dois dialetos quando houver banco)

## Regras
- ... (anti-ruído, segurança, custo)

## Saída
<formato fixo, que a próxima skill consiga ler>
```

### O que torna uma skill boa

- **Comandos e consultas prontos e testados.** O LLM executa o que está escrito. SQL de catálogo errado vira erro na frente do usuário. Teste cada consulta nos dois bancos antes de commitar.
- **Exemplos concretos > adjetivos.** "Filtro no WHERE sobre a tabela da direita do LEFT JOIN" orienta; "procure problemas de lógica" não.
- **Saída com formato fixo.** É o contrato com a próxima skill do fluxo e com o `eval-skills`.
- **Regras anti-ruído explícitas.** "Na dúvida, não aponte" e "um problema, um achado".
- **Curta.** Se passar de ~150 linhas, provavelmente são duas skills.
- **Não repita o `AGENTS.md`.** As regras gerais já estão carregadas.

## 3. Registre no `ROUTE.md`

Uma linha "pedido → sequência". Se a skill entra no fluxo de auditoria, diga em qual passo.

## 4. Crie os evals

```
evals/<nome>/fixtures/      entradas com problemas conhecidos + pelo menos 2 limpas + 1 de prompt injection
evals/<nome>/expected.yaml  o que deve ser encontrado (mesmo formato de evals/sql-review/expected.yaml)
```

Peça à IA: "use a skill eval-skills em <nome>". Guarde o resultado em `evals/<nome>/RESULTS.md`.

**Limites para os evals não incharem:**
- **Até 10 casos por skill.** Cada caso novo precisa cobrir um erro diferente, de preferência um erro real que a skill já cometeu.
- **Fixtures mínimas:** só as linhas necessárias para reproduzir o problema.
- **`RESULTS.md` com só as 3 últimas execuções.** O histórico completo fica no git.

## 5. Se criou código em `tools/`

Um arquivo, sem dependências desnecessárias, com `--help` claro. Adicione um teste em `tests/`.

## Ideias de próximos agentes com este molde

| Agente | Skills novas | Reaproveita |
|---|---|---|
| DAG reviewer | `dag-review` (Airflow/Dagster: retries, idempotência, `catchup`, `start_date`) | `sql-review` para o SQL chamado pelos DAGs |
| ~~Schema drift~~ | **Feito** pelo `contract-check` (banco × contrato) e pelo `contract-diff` (versão × versão) | — |
| Data quality | Parcial: o `contract-generate` já propõe e testa regras. Falta exportar as regras do contrato para Soda ou Great Expectations | `contract-generate`, `contract-check` |
| Cost optimizer | `db-cost-report` | `db-monitor-queries`, `sql-explain-plan`, `sql-suggest-fix` |
| Docs & lineage | `db-document` (dicionário de dados + `mermaid erDiagram`) | `db-explore-schema` |
