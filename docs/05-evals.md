# 5. Evals: como saber se o agente está bom

Um agente sem eval é uma opinião. Com eval, cada mudança de prompt, modelo ou regra vira um número que você compara.

## Como funciona aqui

```
evals/fixtures/*.sql   ← SQL de exemplo, cada um com problemas conhecidos (ou limpo)
evals/expected.yaml    ← o que DEVE ser encontrado em cada um
evals/run_evals.py     ← roda o agente em cada fixture e compara
```

Um item esperado casa com um achado se todos os campos informados baterem:

```yaml
- file: 02_left_join_filter_in_where.sql
  dialect: snowflake
  expect:
    - {category: [correctness, cardinality], lines: [9, 10], min_severity: warning}
```

O item é deliberadamente **frouxo onde o LLM varia** (aceita duas categorias e um intervalo de linhas) e **rígido onde importa** (precisa ser pelo menos `warning`, nas linhas do problema).

Arquivos limpos usam `expect_none: true`: qualquer achado `warning` ou `error` neles conta como **falso positivo**.

## Rodando

```powershell
python -m agents.sql_reviewer.evals.run_evals --no-llm      # só regras, offline
python -m agents.sql_reviewer.evals.run_evals               # workflow + LLM
python -m agents.sql_reviewer.evals.run_evals --mode agent
python -m agents.sql_reviewer.evals.run_evals --case 03 --show    # um caso, com todos os achados
python -m agents.sql_reviewer.evals.run_evals --json resultado.json
```

## Resultados de referência (DeepSeek `deepseek-chat`, 28/11/2026)

| Execução | Casos | Recall | Falsos positivos | Extras | Tokens |
|---|---|---|---|---|---|
| `--no-llm` | 12/12 | 100% (8/8 das regras) | 0 | 0 | 0 |
| workflow | 12/12 | 100% (12/12) | 0 | 6 | ~20 mil |
| agent | 12/12 | 100% (13/13) | 0 | 8 | ~58 mil |

O modo agent tem um item a mais (13 contra 12): o caso 11, que só é obrigatório quando o agente pode abrir outros arquivos.

**Exemplo real de como o eval guia o prompt:** na primeira versão do `prompt.md`, o modo workflow tinha **11 extras**, muitos deles a mesma causa repetida ou especulação sobre intenção de negócio. Duas linhas novas no prompt ("um problema, um achado" e "não especule sobre a intenção de negócio sem evidência") derrubaram os extras para **6**, sem perder recall.

## Métricas e como ler

- **Recall**: dos problemas plantados, quantos o agente achou. Se cair, o agente ficou cego para algo.
- **Falsos positivos**: alertas em código limpo. É a métrica que decide se as pessoas vão manter o agente ligado.
- **Extras**: achados em arquivos com problema que não estavam no `expected.yaml`. Não são necessariamente errados (às vezes o agente acha algo real que você não plantou), mas leia-os com `--show`. Se forem ruído, endureça o prompt.
- **Tokens**: custo. Compare modos e modelos.

## Regras do jogo

1. **Mudou o `prompt.md`? Rode os evals antes e depois.** Se o recall caiu ou os falsos positivos subiram, desfaça.
2. **LLM varia entre execuções.** Antes de concluir que uma mudança piorou o agente, rode 2 ou 3 vezes.
3. **Achou um erro real do agente no uso do dia a dia?** Vire o caso em fixture. O eval cresce com os erros.
4. **Mantenha casos limpos e de prompt injection.** Eles protegem contra as falhas mais caras: ruído e manipulação.
