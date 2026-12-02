# Data Engineering Agents

Agentes de IA para o dia a dia de engenharia de dados, escritos como **instruções em Markdown** (skills). Quem executa é a ferramenta de IA que você já usa (Claude Code, Codex, Cursor...). Ela lê as instruções, consulta os seus bancos **só para leitura** e devolve um relatório. Não precisa de chave de API nem de código de agente.

Hoje são dois agentes, que se complementam:

| Agente | Responde | Exemplo do que ele pega |
|---|---|---|
| **SQL Reviewer** | "Esta **query** está certa?" | Um join que multiplicava a receita por 2,46; uma "receita" que incluía imposto e frete; duas queries que nem rodavam |
| **Contratos de dados** (padrão [ODCS](https://bitol-io.github.io/open-data-contract-standard/latest/)) | "Este **dado** cumpre o que promete?" | 100.645 posts com autor inexistente; pagamentos registrados 211 dias antes do aluguel; uma mudança de schema que quebraria 5 relatórios |

O SQL Reviewer lê os contratos para entender o **significado** dos dados. Um contrato que diz "`amount` é o salário anual vigente, não o valor pago" transforma um `SUM(amount)` suspeito num erro claro.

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

A IA escolhe sozinha quais skills usar, consultando o [ROUTE.md](ROUTE.md).

## O que os agentes produziram: `examples/`

**Tudo o que os agentes produzem fica em [`examples/`](examples/)**, uma pasta por banco. O resto do projeto é a definição dos agentes (skills, ferramentas) e o treino deles (evals).

| O quê | Onde |
|---|---|
| Queries de exemplo e o contrato ODCS de cada banco | `examples/<banco>/`: os `.sql` e o `contract.odcs.yaml`. Os problemas encontrados nos dados estão no `description.limitations` do contrato |
| Revisão de 24 queries em 5 bancos, com planos de execução e monitoramento | [examples/REVIEW.md](examples/REVIEW.md) |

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
```

O único arquivo gerado é o contrato, no padrão ODCS, em `examples/<banco>/contract.odcs.yaml`. Pendências e vereditos vêm na conversa. Um exemplo do diff detectando uma mudança que quebra 5 queries está em [evals/contract-diff/RESULTS.md](evals/contract-diff/RESULTS.md).

Três princípios:
- **A IA descobre, você promete.** Ela lê o banco e propõe; o contrato só vira `active` quando você aprovar.
- **Toda regra é testada nos dados** antes de entrar. As que falham hoje não viram regra: ficam registradas como problema conhecido no `description.limitations`, e você decide se corrige o dado ou descarta a regra.
- **Contratos válidos de verdade.** Todo YAML passa pelo JSON Schema oficial do ODCS v3.2.0 (também no CI).

## Segurança

- **Só leitura.** Toda consulta passa por `tools/db.ps1`, que recusa escrita. Os scripts de [setup/](setup/) criam um usuário `agent` sem permissão de escrita em cada banco.
- **Senhas ficam no `.env`**, fora do git. A IA nunca as lê.
- **Correções viram script para você** executar. A IA não altera nada no banco.

## Estrutura

```
── O QUE OS AGENTES PRODUZIRAM ─────────────────────────────────────────────
examples/                 uma pasta por banco: queries de exemplo + contract.odcs.yaml
  REVIEW.md               relatórios salvos a pedido

── O QUE DEFINE OS AGENTES ─────────────────────────────────────────────────
AGENTS.md                 regras e mapa do projeto (lido pela IA em toda sessão: mantenha curto)
CLAUDE.md                 aponta para o AGENTS.md
ROUTE.md                  pedido → sequência de skills
.claude/skills/           as skills (uma pasta por skill)
  db-connect, db-explore-schema, db-monitor-queries          banco: acesso, estrutura, saúde
  sql-review, sql-explain-plan, sql-suggest-fix              SQL: revisão, plano, correção
  contract-generate, contract-check, contract-diff           contratos ODCS
  eval-skills                                                avalia uma skill
tools/                    o pouco que é código: regras SQL, consulta read-only e o JSON Schema oficial do ODCS
setup/                    como configurar o .env e o usuário somente leitura
docs/                     arquitetura e como criar skills novas

── O TREINO DOS AGENTES ────────────────────────────────────────────────────
evals/                    casos de teste de cada skill (fixtures + gabarito) e o histórico de resultados
tests/                    testes das regras SQL (pytest)
```

## Documentação

- [docs/arquitetura.md](docs/arquitetura.md): por que skills em vez de código, custo de tokens, segurança em camadas, CLI ou MCP.
- [docs/criando-skills.md](docs/criando-skills.md): como criar uma skill ou um agente novo.
- [setup/README.md](setup/README.md): credenciais e usuário somente leitura.

## Para quem desenvolve

```powershell
.\.venv\Scripts\python -m pytest -q                                                          # regras SQL
.\.venv\Scripts\check-jsonschema --schemafile tools/odcs-json-schema-v3.2.0.json examples/*/contract.odcs.yaml
```

Mudou uma skill? Peça à IA "use a skill eval-skills em <skill>" antes e depois, e compare com o `RESULTS.md` da pasta de evals.

## Em aberto

- [ ] Rodar os evals numa sessão nova (quem escreveu as skills conhecia os gabaritos): `sql-review`, `contract-check`, `contract-diff`
- [ ] Preencher dono e SLA dos contratos, decidir os problemas conhecidos (`limitations`) e promover os primeiros para `active`
- [ ] Revisão automática em PRs via Claude Code em modo headless ([docs/arquitetura.md](docs/arquitetura.md))
- [ ] Open source ou uso interno/portfólio? Divisão dos próximos agentes com o Aron
