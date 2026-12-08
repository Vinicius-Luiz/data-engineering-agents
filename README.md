# Data Engineering Agents

Agentes de IA para o dia a dia de engenharia de dados, escritos como **instruções em Markdown** (skills). Quem executa é a ferramenta de IA que você já usa (Claude Code, Codex, Cursor...). Ela lê as instruções, consulta os seus bancos **só para leitura** e devolve um relatório. Não precisa de chave de API nem de código de agente.

Hoje são três agentes, que se complementam:

| Agente | Responde | Exemplo do que ele pega |
|---|---|---|
| **SQL Reviewer** | "Esta **query** está certa?" | Um join que multiplicava a receita por 2,46; uma "receita" que incluía imposto e frete; duas queries que nem rodavam |
| **Contratos de dados** (padrão [ODCS](https://bitol-io.github.io/open-data-contract-standard/latest/)) | "Este **dado** cumpre o que promete?" | 100.645 posts com autor inexistente; pagamentos registrados 211 dias antes do aluguel; uma mudança de schema que quebraria 5 relatórios |
| **Analista** | "O que os **dados** dizem?" | "Quantos funcionários temos hoje?" respondido com 240.124, e não com os 300.027 de um `COUNT(*)`, porque o contrato define o que é "hoje" |

O SQL Reviewer e o Analista leem os contratos para entender o **significado** dos dados. Um contrato que diz "`amount` é o salário anual vigente, não o valor pago" transforma um `SUM(amount)` suspeito num erro claro.

## Começo rápido

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env        # preencha as credenciais: veja setup/README.md
```

Abra a pasta no Claude Code (ou outra ferramenta de IA com terminal) e peça em português mesmo:

**SQL Reviewer**
- "Revise as queries em `examples/pagila`"
- "Por que esta query está lenta? `<query>`"
- "Faça uma auditoria completa do StackOverflow2010"

**Contratos de dados**
- "Gere o contrato do banco northwind"
- "O db_employees cumpre o contrato?"
- "Mudei o contrato do db_employees. Isso quebra alguém?"
- "O check falhou: por quê, desde quando e quem é afetado?"

**Analista**
- "Quantos funcionários o db_employees tem hoje?"
- "Qual o salário médio atual em Sales?"

A IA escolhe sozinha quais skills usar, consultando o [ROUTE.md](ROUTE.md).

## O que os agentes produziram: `examples/`

**Tudo o que os agentes produzem fica em [`examples/`](examples/)**, uma pasta por banco. O resto do projeto é a definição dos agentes (skills, ferramentas) e o treino deles (evals).

| O quê | Onde |
|---|---|
| Queries de exemplo de cada banco (a entrada) | `examples/<banco>/*.sql` |
| O que os agentes produziram para o banco | `examples/<banco>/results/`: `contract.odcs.yaml` (contrato ODCS), `check.md` (o banco cumpre o contrato?), `triage.md` (por que algo falhou e o que fazer), `review.md` (revisão das queries) e `answers.md` (perguntas respondidas pelo analista) |

## Como os contratos funcionam

```
contract-generate          contract-check                 contract-diff
banco → rascunho ODCS      banco × contrato               contrato antigo × novo
  (status: draft)            (schema e regras)              (quebra? quem é afetado?)
        │                          │                              │
        ▼                          ▼                              ▼
  contract.odcs.yaml +       veredito: CUMPRE /             veredito: QUEBRA /
  o que você decide (dono,   CUMPRE COM RESSALVAS /         COMPATÍVEL, com a versão
  SLA, PII, dados ruins)     NÃO CUMPRE                     certa e os arquivos afetados
                                   │
                                   ▼ falhou?
                             contract-triage
                             desde quando, por quê (dado, regra ou schema),
                             quem é afetado e o que o humano decide
```

O contrato fica em `examples/<banco>/results/contract.odcs.yaml`, no padrão ODCS. Vereditos vêm na conversa, ou em `results/check.md` quando você pede para salvar. Um exemplo do diff detectando uma mudança que quebra 5 queries está em [evals/contract-diff/RESULTS.md](evals/contract-diff/RESULTS.md).

Quatro princípios:
- **A IA descobre, você promete.** Ela lê o banco e propõe; o contrato só vira `active` quando você aprovar.
- **Toda regra é testada nos dados** antes de entrar. As que falham hoje não viram regra: ficam registradas como problema conhecido no `description.limitations`, e você decide se corrige o dado ou descarta a regra.
- **A checagem não depende da IA.** O `tools/contract_compile.py` transforma o contrato em SQL, sempre o mesmo para o mesmo contrato, e traduz para qualquer plataforma (`--dialect duckdb`, `databricks`, `snowflake`, `bigquery`...). A IA só roda e interpreta.
- **Contratos válidos de verdade.** Todo YAML passa pelo JSON Schema oficial do ODCS v3.2.0 (também no CI).

## Segurança

- **Só leitura.** Toda consulta passa por `tools/db.ps1`, que recusa escrita. Os scripts de [setup/](setup/) criam um usuário `agent` sem permissão de escrita em cada banco.
- **Senhas ficam no `.env`**, fora do git. A IA nunca as lê.
- **Correções viram script para você** executar. A IA não altera nada no banco.

## Estrutura

```
── O QUE OS AGENTES PRODUZIRAM ─────────────────────────────────────────────
examples/<banco>/         queries de exemplo do banco (a entrada)
  results/                o que os agentes geraram: contract.odcs.yaml, check.md, triage.md, review.md, answers.md

── O QUE DEFINE OS AGENTES ─────────────────────────────────────────────────
AGENTS.md                 regras e mapa do projeto (lido pela IA em toda sessão: mantenha curto)
CLAUDE.md                 aponta para o AGENTS.md
ROUTE.md                  pedido → sequência de skills
.claude/skills/           as skills (uma pasta por skill)
  db-connect, db-explore-schema, db-monitor-queries          banco: acesso, estrutura, saúde
  sql-review, sql-explain-plan, sql-suggest-fix              SQL: revisão, plano, correção
  contract-generate, contract-check, contract-diff,          contratos ODCS
  contract-triage
  contract-ask                                               analista: responde perguntas pelo contrato
  eval-skills                                                avalia uma skill
tools/                    o pouco que é código: regras SQL, compilador de contratos, consulta read-only e o JSON Schema do ODCS
setup/                    como configurar o .env e o usuário somente leitura
docs/                     arquitetura, como criar skills novas e histórias de uso real (storys/)

── O TREINO DOS AGENTES ────────────────────────────────────────────────────
evals/                    casos de teste de cada skill (fixtures + gabarito) e o histórico de resultados
tests/                    testes das regras SQL e do compilador de contratos (pytest)
```

## Documentação

- [docs/storys/historia-db_employees.md](docs/storys/historia-db_employees.md): **comece por aqui.** A história de tudo o que os agentes fazem, contada num banco real.
- [docs/storys/historia-db_employees-2.md](docs/storys/historia-db_employees-2.md): a continuação: a triagem de falhas e o analista que responde pelo contrato.
- [docs/arquitetura.md](docs/arquitetura.md): por que skills em vez de código, custo de tokens, segurança em camadas, CLI ou MCP.
- [docs/criando-skills.md](docs/criando-skills.md): como criar uma skill ou um agente novo.
- [setup/README.md](setup/README.md): credenciais e usuário somente leitura.

## Para quem desenvolve

```powershell
.\.venv\Scripts\python -m pytest -q                                                          # regras SQL + compilador
.\.venv\Scripts\python tools/contract_compile.py examples/pagila/results/contract.odcs.yaml -d duckdb   # SQL de checagem
.\.venv\Scripts\check-jsonschema --schemafile tools/odcs-json-schema-v3.2.0.json examples/*/results/contract.odcs.yaml
```

Mudou uma skill? Peça à IA "use a skill eval-skills em <skill>" antes e depois, e compare com o `RESULTS.md` da pasta de evals.

## Em aberto

- [ ] Preencher dono e SLA dos contratos, decidir os problemas conhecidos (`limitations`) e promover os primeiros para `active`
- [ ] Revisão automática em PRs via Claude Code em modo headless ([docs/arquitetura.md](docs/arquitetura.md))
- [ ] Open source ou uso interno/portfólio? Divisão dos próximos agentes com o Aron
