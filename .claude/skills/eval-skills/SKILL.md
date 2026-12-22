---
name: eval-skills
description: Avalia uma skill contra os casos conhecidos em evals/<skill>/ (casos.md + gabarito.yaml), sem banco, e reporta recall e falsos positivos na conversa. Use depois de mudar uma skill, ou quando o usuário perguntar se uma skill está boa.
---

# eval-skills

Skills em Markdown não têm teste unitário: elas são avaliadas por casos. Cada skill tem dois arquivos:

- `evals/<skill>/casos.md`: a prova. Uma seção `## Caso NN` por caso, com a entrada (SQL, DAG, contrato ou o resultado das consultas, já como texto).
- `evals/<skill>/gabarito.yaml`: as respostas. O cabeçalho explica como pontuar.

O eval não usa banco nem lake. Quando a skill consultaria algo, o caso já traz o resultado: o que se avalia é o julgamento, não a consulta.

## Passos

1. Leia `casos.md` inteiro. **Não abra o `gabarito.yaml` antes de responder todos os casos**: olhar antes invalida o eval.
2. Para **cada caso**, execute a skill **como faria para o usuário**, no formato de saída dela, usando o que o caso traz no lugar das consultas.
3. Leia o `gabarito.yaml` e **pontue cada caso** pelas regras do cabeçalho. Em casos `expect_none`, qualquer achado `warning` ou `error` é falso positivo.
4. Registre os **extras** (achados fora do gabarito em casos com problema). Não contam contra a skill, mas leia-os: ruído aqui vira ruído para o usuário.

## Saída

Responda **na conversa**. Não grave o resultado em arquivo: uma resposta salva ao lado da prova vira cola na próxima execução. Para comparar antes e depois de uma mudança, rode o eval duas vezes na mesma conversa.

```markdown
## Eval: <skill> · <data> · modelo: <o seu>
| caso | esperado | encontrado | falsos+ | extras | ok |
**Recall:** X/Y · **Falsos positivos:** N · **Extras:** N
**Falhas:** caso → o que faltou ou sobrou, e a hipótese de por quê.
```

## Regras contra vazamento

- **Casos usam só o domínio fictício `loja`**, nunca um banco do projeto: a skill não pode acertar por já conhecer os dados.
- **Exemplo de skill não sai de caso de eval**, e caso não copia exemplo de skill. Se coincidirem, troque nomes e convenções no caso.
- **Entrada e resposta em arquivos separados.** `casos.md` não dá dica da resposta (nada de nome de caso como `pk_duplicada`).
- **Até 10 casos por skill**, cada um cobrindo um erro diferente, com só as linhas necessárias.

## Também existe a parte determinística

`tests/test_sql_rules.py` (pytest) confere, sem LLM, os itens do gabarito do `sql-review` que citam uma regra SR00X:

```powershell
.\.venv\Scripts\python -m pytest -q
```
