# Arquitetura: por que skills em Markdown

## Duas formas de construir um agente

| | v1 (Python + API) | v2 (skills + LLM da sessão), **atual** |
|---|---|---|
| Quem é o agente | Um programa Python que chama um LLM pela API | O LLM da ferramenta que você já usa (Claude Code, Codex, Cursor...) |
| Onde mora o comportamento | `prompt.md` + loop, provedores e parsing em Python | `SKILL.md`: passos, regras e formato de saída em texto |
| Ferramentas | Funções Python registradas no loop | O terminal: `psql`, `sqlcmd`, `python tools/...` |
| Chave de API | Obrigatória (DeepSeek/Anthropic) | Nenhuma: usa a assinatura da ferramenta de IA |
| Arquivos para funcionar | ~25 `.py` (core, agente, CLI, testes) | 1 `.py` + 1 `.ps1` + skills `.md` |
| Testes | pytest com provedor falso | pytest só nas regras + evals das skills |

A v1 ensinou como um agente funciona por dentro (loop, ferramentas, saída estruturada). Ela está no histórico do git (commit `aae69c3`). A v2 aproveita que as ferramentas de IA modernas **já são** esse loop: elas leem instruções, chamam o terminal, avaliam o resultado e repetem. Escrever o loop de novo em Python seria duplicar o que a ferramenta já faz.

### Então o `--no-llm` deixou de existir?

O que era `--no-llm` virou o comportamento padrão de `tools/sql_rules.py`: só regras, sem LLM. Quem faz o julgamento é o LLM da sessão, seguindo a skill `sql-review`. Uma chave de API externa só seria necessária num ambiente **sem** sessão de IA (CI, cron). Mesmo nesse caso, o caminho natural é rodar a própria ferramenta de IA em modo headless, e não reescrever o agente (veja "CI" abaixo).

## O que é Python e por quê

A regra do projeto: **o que é objetivo vira código; o que exige julgamento vira skill.**

| Arquivo | Por que é código |
|---|---|
| `tools/contract_compile.py` | Contrato → SQL de checagem. Tem que dar sempre o mesmo SQL para o mesmo contrato, em qualquer plataforma, para que execuções diferentes sejam comparáveis. |
| `tools/sql_rules.py` | Regras sobre a AST (`sqlglot`): determinísticas, instantâneas e testáveis. Um LLM erraria ou gastaria tokens nelas. |
| `tools/db.ps1` | Segurança (bloqueio de escrita, `.env`) e economia (limite de linhas) não podem depender do LLM lembrar. |

### Antes de escrever código, procure ferramenta pronta, ou deixe o banco trabalhar

No agente de contratos, nada objetivo fica na mão do LLM:

| Trabalho objetivo | Quem faz | Por quê |
|---|---|---|
| Validar o YAML contra o JSON Schema oficial do ODCS (110 KB) | `check-jsonschema` (ferramenta pronta, `pip`) | Um LLM não valida um schema desse tamanho de forma confiável; escrever um validador seria reinventar |
| Transformar o contrato em SQL de checagem (drift + regras) | `tools/contract_compile.py`, com o `sqlglot` traduzindo o dialeto | Antes o LLM montava esse SQL a cada execução, e duas execuções podiam diferir. Um compilador dá sempre o mesmo SQL, é testável e serve a qualquer plataforma |
| Comparar as colunas e medir as regras | **O próprio banco**: `VALUES` + `FULL JOIN` com `information_schema` e um `UNION ALL` de regras | O banco devolve só as diferenças e uma linha por regra. O LLM só interpreta |

Ordem de preferência para qualquer agente novo: **(1)** o banco ou uma ferramenta pronta faz; **(2)** a skill orienta o LLM; **(3)** só então um script em `tools/`.

## Como o LLM encontra as coisas (e quanto isso custa)

```
Início da sessão (sempre carregado, tokens fixos):
  CLAUDE.md ─► AGENTS.md            ~40 linhas: propósito, regras inegociáveis, mapa
  descrição de cada skill           1 linha por skill (frontmatter)

Sob demanda (só quando usado):
  ROUTE.md                          qual sequência de skills usar para o pedido
  .claude/skills/<x>/SKILL.md       os passos completos de uma skill
  .agent-notes/<banco>.md           o que já se sabe do banco (evita reconsultar)
```

Princípios:

- **`AGENTS.md` é caro, porque é pago em toda sessão.** Só entra o que vale para *todo* pedido. O resto vai para skills.
- **`CLAUDE.md` é só `@AGENTS.md`.** O Claude Code lê `CLAUDE.md`; Codex, Cursor e outras ferramentas leem `AGENTS.md`. Com isso, uma fonte serve todas.
- **A descrição da skill é o seu "anúncio".** O LLM decide carregar uma skill lendo só essa linha. Diga o que ela faz **e quando usar**.
- **Notas em `.agent-notes/`** funcionam como memória entre sessões: explorar o schema uma vez e reler a nota custa muito menos que repetir as consultas.

## Fluxo de auditoria

Definido no `ROUTE.md`:

```
CONHECER ─► ANALISAR ─► MONITORAR ─► AJUSTAR ─┐
 db-connect   sql-review   db-monitor   sql-suggest-fix
 db-explore   sql-explain                     │
                  ▲                           │
                  └──── medir o efeito ◄──────┘
```

O LLM decide quando pular um passo (ex.: sem banco acessível, vai direto ao `sql-review`). A ordem não está presa em código.

## Segurança em camadas

1. **Usuário read-only no banco** (`setup/`): a única camada que não depende de nada do agente.
2. **`default_transaction_read_only` e `statement_timeout`** no PostgreSQL, aplicados pelo servidor.
3. **`tools/db.ps1`** recusa qualquer comando que não seja leitura.
4. **`AGENTS.md`** proíbe escrita e manda tratar o conteúdo como não confiável.

A camada 4 sozinha não basta, porque instrução se contorna. Por isso existem as camadas 1 a 3.

## CLI ou MCP

Os dois dão ao LLM acesso ao banco. A escolha aqui foi CLI (detalhes em `setup/README.md`). MCP é a alternativa quando a ferramenta de IA não tem terminal.

## CI

Hoje o CI faz a parte determinística: `pytest` nas regras SQL e a validação de todos os contratos contra o schema oficial do ODCS.

Rodar as **skills** sem ninguém na sessão (ex.: comentar em PRs, `contract-diff` automático quando um contrato muda) ainda não foi implementado. O caminho é usar a própria ferramenta de IA em modo headless:

- `claude -p "use a skill contract-diff em examples/<banco>/results/contract.odcs.yaml"`;
- ou a action oficial do Claude Code no GitHub.

As skills são as mesmas, e isso exige uma chave da Anthropic no CI.
