---
name: db-explore-schema
description: Estuda o modelo de dados de um banco PostgreSQL ou SQL Server (tabelas, volumes, PK, FK, unique, check, índices, views, relacionamentos implícitos) e grava notas em .agent-notes/. Use para entender um banco ou antes de revisar SQL que o consulta.
---

# db-explore-schema

Monta um mapa do banco que o `sql-review` usa para afirmar coisas com certeza, em vez de supor. Exemplos: "esta chave de join é única?", "esta coluna aceita NULL?", "existe índice para este filtro?".

Consultas via `tools/db.ps1` (veja `db-connect`). Só leitura de catálogo: nenhuma consulta aqui varre dados de tabela, exceto o passo 6, que é opcional.

## 0. Antes de começar: reaproveite notas

Procure `.agent-notes/<pg|mssql>_<banco>.md` (ex.: `pg_pagila.md`, `mssql_AdventureWorks2025.md`). Se existir e tiver menos de 7 dias, use-a e pule para o passo 6, se precisar. Releia só as tabelas que o pedido envolve. Isso economiza tokens e tempo.

## 1. Tabelas e volume

**PostgreSQL** (tabelas particionadas aparecem uma vez, já somando as partições):
```sql
SELECT n.nspname || '.' || c.relname AS table_name,
       CASE WHEN c.relkind = 'p'
            THEN (SELECT SUM(GREATEST(ch.reltuples, 0))::bigint FROM pg_inherits i JOIN pg_class ch ON ch.oid = i.inhrelid WHERE i.inhparent = c.oid)
            ELSE c.reltuples::bigint END AS est_rows,
       pg_size_pretty(CASE WHEN c.relkind = 'p'
            THEN (SELECT SUM(pg_total_relation_size(i.inhrelid)) FROM pg_inherits i WHERE i.inhparent = c.oid)::bigint
            ELSE pg_total_relation_size(c.oid) END) AS size,
       c.relkind = 'p' AS partitioned
  FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
 WHERE c.relkind IN ('r', 'p') AND NOT c.relispartition
   AND n.nspname NOT IN ('pg_catalog', 'information_schema') AND n.nspname NOT LIKE 'pg_toast%'
 ORDER BY 2 DESC NULLS LAST LIMIT 200;
```
`est_rows = -1` significa tabela nunca analisada (estatística ausente), não tabela vazia.
**SQL Server**
```sql
SELECT TOP 200 s.name + '.' + t.name AS table_name,
       (SELECT SUM(p.rows) FROM sys.partitions p WHERE p.object_id = t.object_id AND p.index_id IN (0, 1)) AS row_count,
       (SELECT SUM(a.used_pages) * 8 / 1024 FROM sys.partitions p JOIN sys.allocation_units a ON a.container_id = p.partition_id
         WHERE p.object_id = t.object_id) AS size_mb
  FROM sys.tables t JOIN sys.schemas s ON s.schema_id = t.schema_id
 ORDER BY row_count DESC;
```

Banco com muitas tabelas (mais de 200)? Pergunte ao usuário quais schemas interessam, ou foque nas tabelas citadas no pedido.

**Escopo dos passos 1 a 4:** quando o pedido envolve só algumas tabelas (ex.: as lidas pelas queries em revisão), **filtre por elas**. Banco grande sem filtro devolve centenas de linhas à toa:
- passo 1: PostgreSQL `AND n.nspname || '.' || c.relname IN (...)`; SQL Server `WHERE s.name + '.' + t.name IN (...)`;
- passo 4: já filtra por tabela (`table_name IN (...)`), nos dois bancos;
- PostgreSQL: acrescente `AND COALESCE(i.inhparent, con.conrelid) IN ('<schema>.<tabela>'::regclass, ...)` (constraints; compare OIDs, nunca o texto do `regclass`, que omite o schema `public`) ou `AND schemaname || '.' || tablename IN (...)` (índices);
- SQL Server: acrescente `AND OBJECT_SCHEMA_NAME(i.object_id) + '.' + OBJECT_NAME(i.object_id) IN ('<schema>.<tabela>', ...)` (PK/unique/índices) ou `WHERE OBJECT_SCHEMA_NAME(fk.parent_object_id) + '.' + OBJECT_NAME(fk.parent_object_id) IN (...)` (FKs).

## 2. Chaves e constraints (PK, UNIQUE, FK, CHECK)

**PostgreSQL**
```sql
SELECT DISTINCT COALESCE(i.inhparent, con.conrelid)::regclass AS table_name, con.contype AS type,
       pg_get_constraintdef(con.oid) AS definition
  FROM pg_constraint con
  JOIN pg_class c ON c.oid = con.conrelid
  JOIN pg_namespace n ON n.oid = c.relnamespace
  LEFT JOIN pg_inherits i ON i.inhrelid = con.conrelid
 WHERE n.nspname NOT IN ('pg_catalog', 'information_schema') AND con.contype IN ('p', 'u', 'f', 'c')
 ORDER BY 1, 2;
```
(`p` = PK, `u` = unique, `f` = FK, `c` = check. A `definition` da FK já traz `REFERENCES tabela(coluna)`. As constraints de partições saem com o nome da tabela-mãe, sem repetir. Atenção: em alguns bancos, como o pagila, as FKs existem **só** nas partições.)

**SQL Server.** PK e unique, compatível com qualquer nível de compatibilidade:
```sql
SELECT OBJECT_SCHEMA_NAME(i.object_id) + '.' + OBJECT_NAME(i.object_id) AS table_name, i.name,
       CASE WHEN i.is_primary_key = 1 THEN 'PK' WHEN i.is_unique_constraint = 1 THEN 'UQ' ELSE 'UNIQUE IDX' END AS kind,
       STUFF((SELECT ', ' + c.name FROM sys.index_columns ic
                JOIN sys.columns c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
               WHERE ic.object_id = i.object_id AND ic.index_id = i.index_id AND ic.is_included_column = 0
               ORDER BY ic.key_ordinal FOR XML PATH('')), 1, 2, '') AS key_columns
  FROM sys.indexes i
 WHERE OBJECTPROPERTY(i.object_id, 'IsUserTable') = 1 AND i.is_unique = 1
 ORDER BY table_name;
```
FK:
```sql
SELECT OBJECT_SCHEMA_NAME(fk.parent_object_id) + '.' + OBJECT_NAME(fk.parent_object_id) AS child_table,
       STUFF((SELECT ', ' + c.name FROM sys.foreign_key_columns k JOIN sys.columns c ON c.object_id = k.parent_object_id AND c.column_id = k.parent_column_id
               WHERE k.constraint_object_id = fk.object_id ORDER BY k.constraint_column_id FOR XML PATH('')), 1, 2, '') AS child_columns,
       OBJECT_SCHEMA_NAME(fk.referenced_object_id) + '.' + OBJECT_NAME(fk.referenced_object_id) AS parent_table,
       STUFF((SELECT ', ' + c.name FROM sys.foreign_key_columns k JOIN sys.columns c ON c.object_id = k.referenced_object_id AND c.column_id = k.referenced_column_id
               WHERE k.constraint_object_id = fk.object_id ORDER BY k.constraint_column_id FOR XML PATH('')), 1, 2, '') AS parent_columns,
       fk.is_disabled, fk.is_not_trusted
  FROM sys.foreign_keys fk
 ORDER BY child_table;
```
CHECK: `SELECT OBJECT_NAME(parent_object_id) AS table_name, name, definition FROM sys.check_constraints;`

## 3. Índices não únicos

- **PostgreSQL:** `SELECT tablename, indexname, indexdef FROM pg_indexes WHERE schemaname NOT IN ('pg_catalog','information_schema') ORDER BY 1;`
- **SQL Server:** a mesma consulta do passo 2, trocando o filtro por `i.is_unique = 0 AND i.type > 0`.

## 4. Colunas: só das tabelas que importam para o pedido

- **PostgreSQL:** `SELECT table_name, column_name, data_type, is_nullable FROM information_schema.columns WHERE table_schema = '<schema>' AND table_name IN (...) ORDER BY table_name, ordinal_position;`
- **SQL Server:** a mesma consulta em `INFORMATION_SCHEMA.COLUMNS`, com `TABLE_SCHEMA`/`TABLE_NAME`.

## 5. Views usadas pelas queries

Se uma query lê uma view, a granularidade real está na definição dela.

- **PostgreSQL:** `SELECT pg_get_viewdef('<schema>.<view>'::regclass, true);`
- **SQL Server:** `SELECT definition FROM sys.sql_modules WHERE object_id = OBJECT_ID('<schema>.<view>');`

## 6. (Opcional, custa leitura) Confirmar uma suspeita com dados

Só quando um achado depende disso e não há constraint que responda.

- **A chave é única?** Prefira as estatísticas:
  - PostgreSQL: `SELECT attname, n_distinct, null_frac FROM pg_stats WHERE tablename = '<t>';` (`n_distinct = -1` indica coluna única).
  - Se precisar mesmo dos dados: `SELECT <col>, COUNT(*) FROM <t> GROUP BY <col> HAVING COUNT(*) > 1` com `TOP 5`/`LIMIT 5`.

**Custo:** o que pesa é o **tamanho**, não só o número de linhas (colunas largas como `nvarchar(max)`, `text`, `xml` e `bytea` multiplicam o custo de uma varredura). Use a coluna `size` / `size_mb` do passo 1:
- **até 1 GB:** pode varrer, uma consulta por pergunta;
- **de 1 a 5 GB:** varra só se a resposta mudar a conclusão, e diga no relatório quanto custou;
- **acima de 5 GB, ou mais de 10 milhões de linhas:** **pergunte antes**, ou responda pelas estatísticas e diga que não confirmou nos dados.

## 7. Relacionamentos implícitos

Muitos bancos analíticos não declaram FK (ex.: `StackOverflow2010`). Infira pelo nome e pelo tipo (`OwnerUserId` → `Users.Id`, `customer_id` → `customers.customer_id`) e marque como **implícito** nas notas. Nunca trate um relacionamento implícito como garantido.

## Saída: `.agent-notes/<engine>_<banco>.md`

Crie a pasta se não existir. Seja conciso: este arquivo será lido por outras skills.

```markdown
# <banco> (<engine>), explorado em <AAAA-MM-DD>
## Tabelas (top por volume)
| tabela | linhas | PK | unique |
## Relacionamentos
| filha.coluna | → pai.coluna | tipo (FK declarada / FK não confiável / implícito) | cardinalidade |
## Pontos de atenção
- FK desabilitada ou is_not_trusted; tabela sem PK; coluna de join nullable; tabela grande sem índice na coluna de filtro comum.
```

Ao usuário, responda com um resumo de 5 a 10 linhas e o caminho do arquivo. Se pedirem um diagrama ER, gere um bloco `mermaid erDiagram` com as tabelas centrais (no máximo 15).
