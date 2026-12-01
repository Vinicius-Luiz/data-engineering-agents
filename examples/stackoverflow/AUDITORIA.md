# Auditoria: StackOverflow2010 (SQL Server) · 2026-12-01

Exemplo real do fluxo de auditoria do `ROUTE.md`, executado seguindo as skills ao pé da letra. Query auditada: [`top_users_2009.sql`](top_users_2009.sql).

---

## 1. CONHECER: `db-connect` → `db-explore-schema`

```
Banco: SQL Server 2025 17.0 (localhost) · login: Windows · sysadmin: sim (recomendado usar read-only, veja setup/)
Bancos: AdventureWorks2025 (QS on), StackOverflow2010 (compat 100, QS off), WideWorldImporters (QS on)
```

Notas completas em `.agent-notes/mssql_StackOverflow2010.md` (fora do git). O essencial:

- 10 tabelas; `Votes` com 10,1 mi linhas, `Comments` com 3,9 mi, `Posts` com 3,7 mi, `Users` com 299 mil.
- **Nenhuma FK, nenhum CHECK, nenhum índice secundário:** só as PKs clusterizadas em `Id`.
- Relacionamentos inferidos pelo nome: `Posts.OwnerUserId → Users.Id`, `Comments.PostId → Posts.Id` (N:1, implícitos).

## 2. ANALISAR: `sql-review` + `sql-explain-plan`

## SQL Review: top_users_2009.sql (tsql)
1 arquivo · 🔴 2 erros · 🟡 2 avisos · 🔵 1 info · schema: consultado em StackOverflow2010

### 🔴 `top_users_2009.sql:13` · cardinality
`Comments` tem N linhas por post (`Comments.PostId → Posts.Id`, N:1). O `LEFT JOIN` com `Comments` repete cada post uma vez por comentário. Com isso, `SUM(p.Score)` soma o score do post N vezes e `COUNT(p.Id)` conta comentários, não posts.
**Sugestão:** contar os comentários por post numa CTE antes do join (veja a correção).

### 🔴 `top_users_2009.sql:14` · correctness
O filtro `WHERE YEAR(p.CreationDate) = 2009` está sobre a tabela da direita do `LEFT JOIN`. Usuários sem post viram `NULL`, o filtro os descarta e o `LEFT` vira `INNER`. Isso contradiz o comentário da linha 2 ("usuários sem nenhum post também devem aparecer").
**Sugestão:** levar o filtro para dentro do lado dos posts (CTE ou `ON`).

### 🟡 `top_users_2009.sql:8` · correctness
`SUM(p.Score) / COUNT(p.Id)` é divisão inteira em T-SQL (`Score` é `int`): a média é truncada. Depois que o `LEFT JOIN` for corrigido, usuários sem post vão causar **divisão por zero**.
**Sugestão:** `CAST(SUM(p.Score) AS DECIMAL(18,2)) / NULLIF(COUNT(p.Id), 0)`.

### 🟡 `top_users_2009.sql:15` · correctness
`GROUP BY u.DisplayName, u.Reputation`: a chave de `Users` é `Id`, e `DisplayName` não é único (não há constraint). Usuários diferentes com o mesmo nome e a mesma reputação são somados juntos.
**Sugestão:** agrupar por `u.Id` e exibir o nome.

### 🔵 `top_users_2009.sql:14` · SR005
Função aplicada à coluna no filtro (`YEAR(p.CreationDate)`): impede o uso de índice.
**Sugestão:** `p.CreationDate >= '20090101' AND p.CreationDate < '20100101'`.

## Plano: top_users_2009 (SQL Server, estimado)
**Gargalo:** `Clustered Index Scan` em `Posts` (3,7 mi) e em `Comments` (3,9 mi), unidos por `Hash Match`. Custo estimado: **930,7**.
**Por quê:** não existe índice em `Posts.OwnerUserId`, `Posts.CreationDate` nem `Comments.PostId`. Além disso, o filtro de 2009 é aplicado (`Filter` + `datepart(year, ...)`) só **depois** do join com `Users`, então todos os posts de todos os anos entram no join.
**Próximo passo:** `sql-suggest-fix`: reescrita (correção semântica) + índices.

## 3. MONITORAR: `db-monitor-queries`

Fonte: cache de planos (Query Store desligado neste banco) · período: desde a última execução.

| # | query | execuções | total ms | leituras lógicas |
|---|---|---|---|---|
| 1 | top_users_2009 (original) | 1 | 3.016 | 985.348 |
| 2 | top_users_2009_fixed | 1 | 2.782 | 986.722 |

**Sinais:** nenhum índice sugerido pelo otimizador (DMV vazia neste banco); nenhum índice sem uso (não há índices secundários).

## 4. AJUSTAR: `sql-suggest-fix`

## Correção: top_users_2009.sql
**Achado:** fan-out `Posts × Comments`, `LEFT JOIN` anulado, divisão inteira, `GROUP BY` por nome (seção 2).
**Proposta:** reescrita → [`top_users_2009_fixed.sql`](top_users_2009_fixed.sql).

**Validação:**
- Regras: 0 achados.
- Plano estimado: 930,7 → **740,9** (−20%). Uma primeira tentativa usava a CTE de posts duas vezes e **subia** para 1.341,7; foi descartada nesta validação.
- **Semântica: muda, de propósito.** Resultado real nas duas versões:

| | original | corrigida |
|---|---|---|
| Jon Skeet `total_score` | 315.975 (inflado 3,25 vezes pelos comentários) | **97.113** |
| Jon Skeet `avg_score` | 22 (inteiro, errado) | **18,92** |
| 2º lugar | cletus | **Marc Gravell** |
| Usuários sem post em 2009 | excluídos | incluídos, com 0 |

**Índices** (para o humano aplicar; as leituras só caem com eles, porque hoje as duas versões varrem tudo):

```sql
-- Motivo: Clustered Index Scan em Posts (3,7 mi) para filtrar um ano; join por OwnerUserId sem índice.
-- Efeito esperado: Scan → Index Seek por intervalo de CreationDate, já cobrindo OwnerUserId e Score.
-- Risco: ~100 MB; ONLINE = ON disponível nesta edição (Developer).
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Posts_CreationDate' AND object_id = OBJECT_ID('dbo.Posts'))
    CREATE INDEX IX_Posts_CreationDate ON dbo.Posts (CreationDate) INCLUDE (OwnerUserId, Score) WITH (ONLINE = ON);

-- Motivo: Clustered Index Scan em Comments (3,9 mi) para agrupar por PostId.
-- Efeito esperado: agregação por PostId lendo um índice estreito, em vez da tabela com o texto dos comentários.
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Comments_PostId' AND object_id = OBJECT_ID('dbo.Comments'))
    CREATE INDEX IX_Comments_PostId ON dbo.Comments (PostId) WITH (ONLINE = ON);
```

**Como aplicar:** rode no SSMS ou no DBeaver com o seu login. Depois, peça à IA "use db-monitor-queries no StackOverflow2010" e compare `avg_reads` com a tabela da seção 3.
