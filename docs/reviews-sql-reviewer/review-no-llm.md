## SQL Reviewer

**17** arquivo(s) revisado(s) · 🔴 0 erro(s) · 🟡 1 aviso(s) · 🔵 1 info

### 🔵 `sql/sia/004_Data_Analysis__SQL_111.sql:29` · SR004 · performance (regra)

ORDER BY dentro de subquery/CTE sem LIMIT: a maioria dos bancos não garante essa ordem no resultado final, então o custo da ordenação é desperdiçado.

**Sugestão:** Remova o ORDER BY interno e ordene só na query externa (ou adicione LIMIT, se for um top-N).

### 🟡 `sql/sia/004_Data_Analysis__SQL_201.sql:5` · SR001 · maintainability (regra)

SELECT * traz todas as colunas: quebra silenciosamente quando a tabela de origem muda e, em warehouses colunares, lê (e cobra) colunas que ninguém usa.

**Sugestão:** Liste explicitamente as colunas necessárias.


<sub>modo: workflow · dialeto: genérico · llm: desligado</sub>
