# 1. O que é um agente (e quando você não precisa de um)

## A definição curta

Um **agente** é um programa em que um LLM recebe um **objetivo** e um conjunto de **ferramentas**, e decide sozinho quais ferramentas usar e em que ordem, repetindo até concluir.

```
        objetivo ─┐
                  ▼
   ┌──────────► LLM ──── "terminei" ───► resposta final
   │             │
   │     "chame read_file(x)"
   │             ▼
   └── resultado ◄── seu código executa a ferramenta
```

O ponto central: **o modelo nunca executa nada**. Ele só escreve um pedido estruturado ("quero chamar `read_file` com `path=a.sql`"). Quem executa é o seu código, que pode recusar, validar ou limitar o pedido. Isso é o que torna um agente seguro de construir.

## Os três níveis

Nem todo problema precisa de agente. O CLAUDE.md do projeto define três níveis. A regra é **usar o mais simples que resolve**:

| Nível | O que é | Quem decide os passos | Exemplo neste projeto |
|---|---|---|---|
| 1. Chamada simples | Um prompt, uma resposta | Ninguém, é um passo só | "Explique esta query" |
| 2. Workflow | Passos fixos em código, com o LLM em alguns deles | **Você**, no código | `sql-reviewer` no modo `workflow`: regras → 1 chamada ao LLM → validação |
| 3. Agente | O LLM escolhe ferramentas e ordem, em loop | **O modelo** | `sql-reviewer --mode agent`: o modelo decide abrir outros arquivos |

### Por que não usar sempre o nível 3?

Os números do próprio eval deste projeto respondem (12 arquivos, DeepSeek):

| Modo | Casos aprovados | Tokens |
|---|---|---|
| `workflow` | 12/12 | ~20 mil |
| `agent` | 12/12 | ~58 mil |

O agente custou **quase 3 vezes mais** para o mesmo placar geral. Ele só ganhou num caso: o `11_join_needs_context.sql`, em que a resposta certa dependia de abrir **outro** arquivo para ver que a chave do join não era única. Esse é o critério:

> Suba para agente quando a tarefa precisa **descobrir informação que você não consegue prever** quais arquivos, tabelas ou dados serão necessários.

Se você consegue escrever "primeiro faça A, depois B, depois C", isso é um workflow. Escreva os passos em código: fica mais barato, mais rápido e mais previsível.

## Peças que todo agente tem

| Peça | Pergunta que responde | Neste projeto |
|---|---|---|
| **Prompt de sistema** | Quem você é, o que procura, como responde? | [`agents/sql_reviewer/prompt.md`](../agents/sql_reviewer/prompt.md) |
| **Ferramentas** | O que você pode fazer no mundo? | [`core/tools/`](../core/tools/) e [`agents/sql_reviewer/tools.py`](../agents/sql_reviewer/tools.py) |
| **Loop** | Como pedidos de ferramenta viram resultados, e quando parar? | [`core/loop.py`](../core/loop.py) |
| **Provedor de LLM** | Qual modelo, por qual API? | [`core/llm.py`](../core/llm.py) |
| **Saída estruturada** | Como transformar texto em dados confiáveis? | [`core/structured.py`](../core/structured.py) e [`core/output.py`](../core/output.py) |
| **Limites** | Quanto pode gastar, quantas voltas pode dar? | `limits:` em [`config.yaml`](../agents/sql_reviewer/config.yaml) |
| **Evals** | Como sei que ficou bom, e que não piorou? | [`agents/sql_reviewer/evals/`](../agents/sql_reviewer/evals/) |

Cada uma tem um capítulo em [02-anatomia.md](02-anatomia.md).

## Para ver o loop acontecendo

```powershell
sql-reviewer review agents/sql_reviewer/evals/fixtures/11_join_needs_context.sql --mode agent -v
```

O `-v` mostra cada volta: o que o modelo pediu, qual ferramenta rodou e quantos tokens gastou.
