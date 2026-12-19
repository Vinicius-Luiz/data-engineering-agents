---
name: db-monitor-queries
description: Lista as queries que mais consomem recursos e os sinais de saúde do banco (índices sem uso, índices faltando, tabelas lidas por varredura) a partir do Query Store/DMVs do SQL Server ou do pg_stat_statements/pg_stat_* do PostgreSQL. Use para monitorar ou para medir o efeito de um ajuste.
---

# db-monitor-queries

Mostra o que **de fato** pesa no banco, com base nas estatísticas que o próprio banco coleta. Não executa as queries monitoradas.

Consultas via `tools/db.ps1 -Engine <pg|mssql> -Database <banco>`.

**Não se aplica ao lake.** O DuckDB não tem servidor nem histórico de consultas: cada chamada do `tools/db.ps1 -Engine duckdb` abre um banco novo em memória. Para uma receita do ouro lenta, use o `sql-explain-plan` com `EXPLAIN ANALYZE`.

## SQL Server

**1. Top queries (Query Store).** Precisa de `is_query_store_on = 1` (veja `db-connect`):
```sql
SELECT TOP 15 q.query_id,
       LEFT(REPLACE(REPLACE(qt.query_sql_text, CHAR(13), ' '), CHAR(10), ' '), 150) AS query_text,
       SUM(rs.count_executions) AS executions,
       CAST(SUM(rs.avg_duration * rs.count_executions) / 1000.0 AS DECIMAL(18,1)) AS total_ms,
       CAST(SUM(rs.avg_duration * rs.count_executions) / NULLIF(SUM(rs.count_executions), 0) / 1000.0 AS DECIMAL(18,1)) AS avg_ms,
       CAST(AVG(rs.avg_logical_io_reads) AS DECIMAL(18,0)) AS avg_reads,
       COUNT(DISTINCT p.plan_id) AS plans
  FROM sys.query_store_query q
  JOIN sys.query_store_query_text qt ON qt.query_text_id = q.query_text_id
  JOIN sys.query_store_plan p ON p.query_id = q.query_id
  JOIN sys.query_store_runtime_stats rs ON rs.plan_id = p.plan_id
 WHERE qt.query_sql_text NOT LIKE '%sys.%' AND qt.query_sql_text NOT LIKE '%INFORMATION_SCHEMA%'
 GROUP BY q.query_id, qt.query_sql_text
 ORDER BY total_ms DESC;
```
`plans > 1` indica possível regressão de plano: compare os planos daquele `query_id`.

Query Store desligado? Use o cache de planos (perde dados quando o servidor reinicia). O banco vem dos atributos do plano, porque `dm_exec_sql_text.dbid` é NULL para SQL ad hoc:
```sql
SELECT TOP 15 LEFT(REPLACE(REPLACE(t.text, CHAR(13), ' '), CHAR(10), ' '), 150) AS query_text, s.execution_count,
       s.total_elapsed_time / 1000 AS total_ms, s.total_elapsed_time / 1000 / NULLIF(s.execution_count, 0) AS avg_ms,
       s.total_logical_reads / NULLIF(s.execution_count, 0) AS avg_reads
  FROM sys.dm_exec_query_stats s
 CROSS APPLY sys.dm_exec_sql_text(s.sql_handle) t
 CROSS APPLY sys.dm_exec_plan_attributes(s.plan_handle) a
 WHERE a.attribute = 'dbid' AND CONVERT(int, a.value) = DB_ID()
   AND t.text NOT LIKE '%sys.%' AND t.text NOT LIKE '%INFORMATION_SCHEMA%'
 ORDER BY s.total_elapsed_time DESC;
```

**2. Índices que o otimizador pediu** (valem desde o último restart):
```sql
SELECT TOP 10 d.statement AS table_name, d.equality_columns, d.inequality_columns, d.included_columns,
       s.user_seeks, CAST(s.avg_user_impact AS INT) AS impact_pct
  FROM sys.dm_db_missing_index_details d
  JOIN sys.dm_db_missing_index_groups g ON g.index_handle = d.index_handle
  JOIN sys.dm_db_missing_index_group_stats s ON s.group_handle = g.index_group_handle
 WHERE d.database_id = DB_ID() ORDER BY s.user_seeks * s.avg_user_impact DESC;
```

**3. Índices sem uso** (custam escrita e espaço, sem ajudar leitura):
```sql
SELECT OBJECT_SCHEMA_NAME(i.object_id) + '.' + OBJECT_NAME(i.object_id) AS table_name, i.name AS index_name,
       ISNULL(u.user_seeks + u.user_scans + u.user_lookups, 0) AS reads, ISNULL(u.user_updates, 0) AS writes
  FROM sys.indexes i
  LEFT JOIN sys.dm_db_index_usage_stats u ON u.object_id = i.object_id AND u.index_id = i.index_id AND u.database_id = DB_ID()
 WHERE OBJECTPROPERTY(i.object_id, 'IsUserTable') = 1 AND i.type > 0 AND i.is_primary_key = 0 AND i.is_unique = 0
   AND ISNULL(u.user_seeks + u.user_scans + u.user_lookups, 0) = 0
 ORDER BY writes DESC;
```

## PostgreSQL

**1. Top queries.** Exige a extensão `pg_stat_statements`. A view mostra o **servidor inteiro**, então basta a extensão existir em **um** banco qualquer. Descubra em qual:
```sql
SELECT datname FROM pg_database WHERE datallowconn;  -- depois, em cada um até achar:
SELECT extname FROM pg_extension WHERE extname = 'pg_stat_statements';
```
Conecte nesse banco (`-Database <banco com a extensão>`) e filtre pelo banco que você está monitorando:
```sql
SELECT queryid, calls, round(total_exec_time::numeric, 1) AS total_ms, round(mean_exec_time::numeric, 1) AS avg_ms,
       rows, shared_blks_read, left(regexp_replace(query, '\s+', ' ', 'g'), 150) AS query
  FROM pg_stat_statements
 WHERE dbid = (SELECT oid FROM pg_database WHERE datname = '<banco monitorado>')
   AND query NOT ILIKE '%pg_catalog%' AND query NOT ILIKE '%pg_stat%' AND query NOT ILIKE '%information_schema%'
 ORDER BY total_exec_time DESC LIMIT 15;
```
Se nenhum banco tiver a extensão, diga ao usuário que habilitá-la exige `shared_preload_libraries = 'pg_stat_statements'` no `postgresql.conf`, um restart e `CREATE EXTENSION pg_stat_statements;` em um banco (ação dele). Siga com os passos 2 e 3.

**2. Tabelas lidas por varredura:**
```sql
SELECT relname, seq_scan, seq_tup_read, idx_scan, n_live_tup, n_dead_tup, last_autovacuum, last_autoanalyze
  FROM pg_stat_user_tables ORDER BY seq_tup_read DESC LIMIT 15;
```
`seq_tup_read` alto com `idx_scan` baixo em tabela grande pode indicar índice faltando. `n_dead_tup` alto indica vacuum atrasado. `n_live_tup = 0` com `last_autoanalyze` vazio numa tabela que tem dados significa **contadores zerados** (restart sem desligamento limpo, ou banco restaurado), não tabela vazia. Nesse caso, use `reltuples` (`db-explore-schema`) e diga que os contadores não são confiáveis.

**3. Índices sem uso:**
```sql
SELECT relname AS table_name, indexrelname AS index_name, idx_scan, pg_size_pretty(pg_relation_size(indexrelid)) AS size
  FROM pg_stat_user_indexes WHERE idx_scan = 0 ORDER BY pg_relation_size(indexrelid) DESC LIMIT 15;
```

## Como interpretar

- As estatísticas valem desde o último restart ou reset. Diga o período quando souber.
- Num banco de exemplo ou de desenvolvimento, as top queries podem ser do próprio agente ou do usuário explorando. Filtre e avise.
- Ranking por **total** mostra o que mais pesa no servidor; por **média**, o que mais demora para o usuário. Mostre os dois quando divergirem.
- Índice "sem uso" e índice "faltando" são **sinais, não ordens**: confirme com o plano (`sql-explain-plan`) antes de sugerir.

## Saída

```markdown
## Monitoramento: <banco> (<engine>) · fonte: <Query Store | cache de planos | pg_stat_statements | pg_stat_*> · período: <desde quando>
| # | query (resumo) | execuções | total ms | média ms | leituras | observação |
**Sinais:** índices sugeridos (N), índices sem uso (N), tabelas com varredura alta (N): 1 linha cada, com a principal.
**Próximo passo:** quais itens merecem `sql-explain-plan` ou `sql-suggest-fix`.
```

Para medir o efeito de um ajuste, rode antes e depois e compare `avg_ms` e `avg_reads` da mesma query (pelo `query_id`/`queryid`).
