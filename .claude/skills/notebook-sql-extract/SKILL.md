---
name: notebook-sql-extract
description: Extrai as queries SQL embutidas em notebooks Jupyter (spark.sql, variáveis SQL_*, f-strings, .format(), células %%sql) para arquivos .sql revisáveis. Use quando o SQL a revisar estiver dentro de .ipynb.
---

# notebook-sql-extract

## Passos

1. Rode o extrator, apontando para a pasta (ou um `.ipynb`) e um destino:
   ```powershell
   .\.venv\Scripts\python tools/extract_sql_from_notebooks.py "<pasta dos notebooks>" sql/<nome-do-projeto>
   ```
2. Confira a contagem por notebook. Um notebook com SQL que gerou 0 arquivos provavelmente monta a query de um jeito que o extrator não conhece (concatenação, leitura de arquivo). Nesse caso, leia as células e extraia manualmente.
3. Dialeto: `spark.sql(...)` → `spark`. `pd.read_sql`/`cursor.execute` → o dialeto do banco conectado.
4. Siga para `sql-review` na pasta de destino.

## O que o extrator faz com templates

| No notebook | No `.sql` |
|---|---|
| `f'''... LIMIT {n}'''` com `n = 10` na mesma célula | `LIMIT 10` |
| `'''... = '{0}' ...'''.format(x)` | `= '__PARAM_1__'` |
| `{1}` sozinho na linha (filtro opcional `AND ...`) | `/* PARAM_2: fragmento ({1}) */` |

Cada arquivo começa com um cabeçalho dizendo o notebook, a célula e o significado de cada placeholder. Placeholders não são erro de SQL. Mas SQL montado com `.format()`/f-string a partir de **entrada de usuário** é achado de `security` no `sql-review`.
