# 4. Criando um novo agente (passo a passo)

Use o SQL reviewer como referência, e [`agents/_template/`](../agents/_template/) como ponto de partida.

## Passo 0: escreva o agente numa frase e escolha o nível

> "Recebe **X**, procura **Y**, entrega **Z** em formato **W**."

Exemplo para o próximo agente da lista: *"Recebe um DAG do Airflow, procura falta de retries, tarefas não idempotentes e dependências erradas, e entrega achados com linha e sugestão."*

Depois responda: **dá para escrever os passos em ordem?**

- Sim → **workflow** (nível 2). Comece aqui quase sempre.
- Não, porque precisa descobrir o que investigar → **agente** (nível 3).

## Passo 1: copie o template

```powershell
Copy-Item -Recurse agents/_template agents/dag_reviewer
```

| Arquivo | O que você preenche |
|---|---|
| `prompt.md` | Papel, o que procurar (com exemplos), regras anti-ruído, formato JSON |
| `rules.py` | Checagens determinísticas, se houver (AST do Python com `ast`, parse de YAML...) |
| `tools.py` | Ferramentas específicas (só no modo agente) |
| `agent.py` | A função `review()`: descobrir arquivos → regras → LLM → `Report` |
| `config.yaml` | Defaults e limites |
| `cli.py` | Normalmente só troca o nome |
| `evals/` | Fixtures e `expected.yaml` |

## Passo 2: escreva os evals ANTES do prompt

Parece invertido, mas é o que dá direção:

1. Crie de 5 a 10 arquivos de exemplo em `evals/fixtures/`, cada um com **um** problema conhecido.
2. Inclua **pelo menos 2 arquivos limpos**. Eles medem o ruído, que é o que faz as pessoas desligarem um agente.
3. Inclua **1 caso de prompt injection**.
4. Escreva em `expected.yaml` o que deve ser encontrado (veja o capítulo 5).

## Passo 3: comece só com as regras determinísticas

Tudo que é objetivo vira código. Rode os evals com `--no-llm`. Você vai se surpreender com quanto já é coberto sem gastar nada.

## Passo 4: adicione o LLM no modo workflow

- Reaproveite `core.llm.get_provider`, `core.structured.extract_json` e `core.output`.
- Mande ao modelo: o conteúdo numerado por linha, os achados das regras ("não repita") e o contexto mínimo necessário.
- Valide tudo o que voltar (o padrão de `parse_llm_findings`).

## Passo 5: só se o eval mostrar necessidade, adicione ferramentas

Se há casos em que o agente erra **por falta de contexto** (e não por prompt ruim), crie ferramentas:

- comece pelas de `core/tools/files.py` (já seguras);
- crie ferramentas específicas que devolvam **resumos**, não dumps (veja `analyze_sql_file`);
- passe tudo para `core.loop.run_agent` com limites.

## Passo 6: CLI, Action e documentação

- Adicione o script em `pyproject.toml` → `[project.scripts]`.
- Copie e ajuste o `action.yml`.
- Documente **o que o agente lê e o que escreve** (regra de segurança do CLAUDE.md).

## Checklist antes de chamar de pronto

- [ ] Evals passando, com recall e falsos positivos registrados
- [ ] Testes offline com `FakeProvider` (sem rede)
- [ ] `--no-llm` funciona
- [ ] Limites de custo configurados
- [ ] Ferramentas só leem dentro da sandbox
- [ ] Conteúdo de entrada tratado como não confiável no prompt
- [ ] README do agente diz o que ele lê e o que escreve

## Ideias que este molde já suporta

| Agente | Regras determinísticas | O que o LLM faz | Ferramentas (se agente) |
|---|---|---|---|
| **DAG reviewer** | `ast` do Python: `retries` ausente, `catchup` padrão, `start_date` dinâmico | Idempotência, dependências lógicas | Ler outros DAGs, ler SQL chamado pelo DAG |
| **Schema drift** | Diff de DDL (coluna removida, tipo mudado) | Avaliar impacto | Buscar quem usa a coluna (`find_table_definition` generalizado) |
| **Data quality** | Colunas sem teste | Sugerir testes (Great Expectations, Soda) | Ler amostra do schema |
| **Cost optimizer** | Parse do histórico de queries | Sugerir particionamento e clustering | Consultar `INFORMATION_SCHEMA` (somente leitura) |
| **Docs & lineage** | Extrair tabelas e colunas com `sqlglot` (já existe em `describe_sql`) | Escrever descrições | Ler arquivos relacionados |
