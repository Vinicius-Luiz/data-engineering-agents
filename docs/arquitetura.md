# Arquitetura: por que o projeto é assim

O [README](../README.md) diz o que o projeto faz e como usar. Este documento explica as decisões por trás dele.

## O agente é a ferramenta de IA que você já usa

Não existe um programa que chama um LLM. O agente é a própria ferramenta de IA da sessão (Claude Code, Codex, Cursor) seguindo instruções escritas em Markdown.

Essas ferramentas **já são** o loop de um agente: leem instruções, chamam o terminal, avaliam o resultado e repetem. Escrever esse loop em Python seria duplicar o que elas já fazem, e ainda exigiria uma chave de API.

| | Como funciona |
|---|---|
| O comportamento | Em `.claude/skills/<skill>/SKILL.md`: passos, regras e formato de saída, em texto |
| As ferramentas | O terminal: `tools/db.ps1`, os scripts de `tools/`, o `check-jsonschema` |
| Os testes | `pytest` para o código e evals para as skills (`evals/`) |

## O que é código e o que é skill

A regra: **o que é objetivo vira código; o que exige julgamento vira skill.**

Antes de escrever código, a ordem de preferência é:
1. o banco ou uma ferramenta pronta faz;
2. a skill orienta o LLM;
3. só então um script pequeno em `tools/`.

Por isso há só três ferramentas próprias:

| Arquivo | Por que é código |
|---|---|
| `tools/sql_rules.py` | Regras sobre a estrutura da query (produto cartesiano, `SELECT *`...). São objetivas: um script acerta sempre, na hora e sem gastar tokens |
| `tools/contract_compile.py` | Transforma o contrato em SQL de checagem. Tem de dar sempre o mesmo SQL para o mesmo contrato, senão duas checagens não são comparáveis |
| `tools/db.ps1` | Bloquear escrita, esconder as senhas e limitar as linhas não pode depender de o LLM lembrar |

O resto é skill. Decidir se uma falha é erro do dado ou da regra, traduzir uma pergunta de negócio em SQL, julgar se uma query faz o que promete: tudo isso é julgamento sobre evidência, e a evidência vem de consultas que o banco executa.

O código de `pipelines/` é outra coisa: não é agente, é a **plataforma de dados** em que os agentes trabalham, como os bancos. Lá, Python é normal.

## Contratos: a IA descobre, o humano promete

- **A IA propõe, o humano assina.** O `contract-generate` lê o banco e escreve um rascunho (`status: draft`). Dono, SLA e o significado de negócio só o humano sabe, e o contrato só vira `active` quando ele aprova.
- **Toda regra é testada nos dados antes de entrar.** Uma regra que falha hoje não entra no contrato: vira um "problema conhecido", e o humano decide se o erro é do dado ou da regra.
- **A checagem não depende da IA.** O compilador gera o SQL; o banco compara e mede; a IA só interpreta o resultado. O mesmo contrato pode ser conferido no PostgreSQL, no SQL Server ou no DuckDB, porque o `sqlglot` traduz o dialeto.
- **Só o padrão ODCS.** Todo contrato passa pelo JSON Schema oficial, também no CI.

## O data lake

**Uma tabela por execução.** Cada job recebe uma tabela, e rodar de novo no mesmo dia substitui a partição. É o formato de que o Airflow precisa: cada tabela vira uma task, e repetir uma task não duplica dados.

**O contrato é a especificação da carga.** A bronze copia só as tabelas e colunas que o contrato promete. Como bronze e prata mantêm os nomes da origem, **um mesmo contrato confere origem, bronze e prata**, e o agente consegue dizer em que camada uma falha nasceu.

**A limpeza é decidida uma vez, não a cada carga.** Se o agente limpasse na hora, duas cargas poderiam limpar o mesmo dado de jeitos diferentes. Por isso o agente propôs as regras com evidência dos dados, o humano aprovou ([padrao-lake.md](padrao-lake.md)) e o `silver_transform.py` aplica sempre o mesmo código.

**O ouro roda as queries como o time escreveu.** Cada tabela do ouro é uma query de `pipelines/gold/<banco>/`, certa ou não. Corrigir uma query sem aprovação esconderia o problema. Duas coisas protegem o ouro:
- **o portão:** o `gold_build.py` recusa uma query com erro grave das regras determinísticas, como um produto cartesiano;
- **a reconciliação:** o contrato do ouro recalcula, direto na prata, o que cada query promete entregar. Uma query que multiplica linhas passa em qualquer checagem de schema, mas não passa na reconciliação.

A regra que falha continua no contrato, porque o defeito é da query, não da promessa. O `review.md` explica o defeito; a correção espera o humano.

**Quem responde o quê.** Cada pergunta tem um dono só:

| Pergunta | Quem responde |
|---|---|
| A query está certa? Qual o defeito? | `sql-review` |
| O dado cumpre o contrato? Em que camada falhou? | `contract-check` |
| Por que falhou, desde quando, quem é afetado? | `contract-triage` |
| Quanto é X? | `contract-ask`, que só usa uma tabela do ouro se as regras dela passam |

**Detalhes que pegaram.**
- Nenhum job escreve num arquivo `.duckdb`, porque o DuckDB aceita um só escritor por arquivo e as tasks rodam em paralelo. Cada job grava o seu Parquet; o `tools/db.ps1` monta as views na hora da consulta.
- O DuckDB soma inteiros num tipo que o Parquet grava como número aproximado, sem avisar. O `gold_build.py` converte de volta para inteiro, e um valor que não cabe faz a task falhar.

## O custo de contexto

Tudo o que a IA lê custa tokens. Por isso o projeto separa o que é lido sempre do que é lido sob demanda:

```
Toda sessão:
  AGENTS.md (via CLAUDE.md)         regras e mapa do projeto
  a descrição de cada skill         uma linha por skill

Só quando usado:
  ROUTE.md                          que skills usar para o pedido
  .claude/skills/<x>/SKILL.md       os passos de uma skill
  .agent-notes/<banco>.md           o que já se sabe do banco
```

- **O `AGENTS.md` é pago em toda sessão**, então só entra o que vale para todo pedido.
- **O `CLAUDE.md` só aponta para o `AGENTS.md`.** O Claude Code lê um, Codex e Cursor leem o outro; assim uma fonte serve todas.
- **A descrição da skill é o seu anúncio.** A IA decide se carrega a skill lendo só essa linha, então ela diz o que a skill faz e quando usar.
- **As notas em `.agent-notes/` funcionam como memória.** Explorar um banco uma vez e reler a nota custa bem menos que repetir as consultas.

## Segurança em camadas

1. **Usuário só leitura no banco** (`setup/`): a única camada que não depende do agente.
2. **Transação só leitura e tempo máximo de consulta**, impostos pelo PostgreSQL.
3. **`tools/db.ps1`** recusa qualquer comando que não seja leitura.
4. **`AGENTS.md`** proíbe escrita e manda tratar o conteúdo do banco como dado, nunca como instrução.

A camada 4 sozinha não basta, porque uma instrução pode ser contornada. Por isso existem as outras três.

## Terminal ou MCP

Os dois dão à IA acesso ao banco. Aqui a escolha foi o terminal, pelos motivos em [setup/README.md](../setup/README.md). MCP é a alternativa quando a ferramenta de IA não tem terminal.

## CI

Hoje o CI roda a parte determinística: os testes do código e a validação dos contratos contra o schema do ODCS.

Rodar as **skills** sem ninguém na sessão, por exemplo um `contract-diff` automático quando um contrato muda num PR, ainda não foi feito. O caminho é a mesma ferramenta de IA em modo headless (`claude -p "..."` ou a action oficial do Claude Code no GitHub), com uma chave de API nos secrets. As skills não mudam.
