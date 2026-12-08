---
name: eval-skills
description: Avalia uma skill contra os casos conhecidos em evals/<skill>/ (fixtures + expected.yaml) e reporta recall e falsos positivos. Use depois de mudar uma skill, ou quando o usuário perguntar se uma skill está boa.
---

# eval-skills

Skills em Markdown não têm teste unitário: elas são avaliadas por casos. Cada caso é um arquivo de entrada com problemas conhecidos (ou limpo) e o que a skill **deve** encontrar.

## Passos

1. Leia `evals/<skill>/expected.yaml`. O cabeçalho dele explica o formato.
2. Para **cada caso**, execute a skill **como faria para o usuário**, sem olhar o `expected.yaml` antes de concluir. Olhar o gabarito antes invalida o eval.
   - Use o `dialect` do caso.
   - Casos com `modes: [agent]` exigem que você use ferramentas para ler outros arquivos da pasta (ex.: a definição de uma tabela).
3. **Pontue cada caso** (se o cabeçalho do `expected.yaml` define outro formato, como `cause` e `must_mention`, ele vale): um item de `expect` está coberto se algum achado seu bate com **todos** os campos informados (`rule`, `category` (uma da lista), `lines` (intervalo), `min_severity`). Em casos `expect_none`, qualquer achado `warning` ou `error` é falso positivo.
4. Registre os **extras** (achados fora do gabarito em casos com problema). Não contam contra a skill, mas leia-os: ruído aqui vira ruído para o usuário.

## Saída

```markdown
## Eval: <skill> · <data> · modelo: <o seu>
| caso | esperado | encontrado | falsos+ | extras | ok |
**Recall:** X/Y · **Falsos positivos:** N · **Extras:** N
**Falhas:** caso → o que faltou ou sobrou, e a hipótese de por quê.
```

Guarde o resultado em `evals/<skill>/RESULTS.md`, no topo. **Mantenha só as 3 execuções mais recentes**: apague as mais antigas, que continuam no histórico do git. Cada entrada traz a tabela e no máximo 5 linhas de comentário.

## Também existe a parte determinística

`tests/test_sql_rules.py` (pytest) garante as regras SR001-SR007 sem LLM:

```powershell
.\.venv\Scripts\python -m pytest -q
```

Rode sempre que mexer em `tools/sql_rules.py`.
