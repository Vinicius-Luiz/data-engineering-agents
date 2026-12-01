# Data Engineering Agents

Agentes de Data Engineering escritos como **skills em Markdown**. Quem executa é a ferramenta de IA que você já usa (Claude Code, Codex, Cursor...): ela lê as skills, consulta os seus bancos em modo **somente leitura** pelo terminal e entrega o resultado. Não é preciso chave de API nem código de agente.

O primeiro agente é o **SQL Reviewer**: revisa queries em qualquer dialeto, confirma suspeitas no schema real do banco, lê planos de execução, monitora o que pesa no servidor e propõe correções.

## Começo rápido

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env        # credenciais: veja setup/README.md
```

Abra a pasta no Claude Code (ou outra ferramenta de IA com terminal) e peça:

- "Revise as queries em `sql/sia` (dialeto spark)"
- "Explore o schema do AdventureWorks2025"
- "Por que esta query está lenta? `<query>`"
- "Faça uma auditoria completa do StackOverflow2010"

O roteamento entre pedido e skills está no [ROUTE.md](ROUTE.md). Um exemplo real do fluxo completo (conhecer → analisar → monitorar → ajustar) está em [examples/stackoverflow/AUDITORIA.md](examples/stackoverflow/AUDITORIA.md).

## Estrutura

```
AGENTS.md                 propósito e regras (carregado em toda sessão: mantenha curto)
CLAUDE.md                 @AGENTS.md
ROUTE.md                  pedido → sequência de skills
.claude/skills/           biblioteca de skills
  db-connect/               acesso e bancos disponíveis
  db-explore-schema/        ER, chaves, constraints, índices, relacionamentos implícitos
  sql-review/               regras + julgamento + schema real
  sql-explain-plan/         plano de execução e gargalos
  db-monitor-queries/       Query Store / pg_stat_statements, índices faltando ou sem uso
  sql-suggest-fix/          correções validadas, entregues como script para o humano
  notebook-sql-extract/     SQL embutido em .ipynb
  eval-skills/              avalia uma skill contra casos conhecidos
tools/
  sql_rules.py              regras determinísticas SR001-SR007 (sqlglot)
  db.ps1                    consulta read-only ao PostgreSQL/SQL Server via .env
  extract_sql_from_notebooks.py
setup/                    guia do .env e scripts de usuário read-only
evals/sql-review/         fixtures + gabarito
tests/test_sql_rules.py   testes das regras (pytest)
docs/                     arquitetura e como criar skills/agentes
```

## Documentação

- [docs/arquitetura.md](docs/arquitetura.md): por que skills em vez de código, custo de tokens, segurança em camadas, CLI ou MCP.
- [docs/criando-skills.md](docs/criando-skills.md): como criar uma skill ou um agente novo.
- [setup/README.md](setup/README.md): credenciais e usuários read-only.

## Desenvolvimento

```powershell
.\.venv\Scripts\python -m pytest -q                                # regras determinísticas
.\.venv\Scripts\python tools/sql_rules.py <pasta> --dialect tsql   # só as regras, sem IA
```

Mudou uma skill? Peça à IA "use a skill eval-skills em sql-review" antes e depois.

## Em aberto

- [ ] Baseline do `eval-skills` para a v2, numa sessão nova (`evals/sql-review/RESULTS.md`)
- [ ] Testar as consultas PostgreSQL das skills (falta preencher o `.env`)
- [ ] Rodar os scripts de `setup/` e trocar o login do Windows pelo usuário read-only
- [ ] CI das skills via Claude Code headless (`docs/arquitetura.md`)
- [ ] Open source ou uso interno/portfólio? Divisão de agentes com o Aron
