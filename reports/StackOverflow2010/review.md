## SQL Review: pipelines/gold/StackOverflow2010 (tsql)
2 arquivo(s) · 🔴 2 erro(s) · 🟡 2 aviso(s) · 🔵 1 info · schema: consultado em banco StackOverflow2010 (SQL Server, 2026-12-03) · contrato: `stackoverflow2010-engajamento` v0.1.0 (draft, ainda não aprovado)
> Revisão feita no dialeto da origem (T-SQL), antes de a query virar receita do ouro. A receita em `pipelines/gold/` só traduziu a sintaxe para o DuckDB (nota no fim de cada `.sql`), então os achados de lógica valem nela.

Ambas as queries compilam (plano estimado). `top_users_2009_fixed.sql`: sem achados.

### 🔴 `top_users_2009.sql:14` · correctness
`WHERE YEAR(p.CreationDate) = 2009` filtra a tabela da direita do `LEFT JOIN dbo.Posts` (linha 10): linhas de usuários sem post ficam com `p.CreationDate` NULL e são descartadas, então o `LEFT JOIN` vira `INNER JOIN`. O cabeçalho (linha 2) pede o contrário: "Usuários sem nenhum post também devem aparecer". Evidência: 199.550 dos 299.398 usuários foram criados em 2010 e não podem ter post de 2009; todos somem do resultado. O plano estimado confirma o `Filter` aplicado depois do `Hash Match (Left Outer Join)`.
**Sugestão:** mover o filtro para a condição do join (ou para uma CTE de posts), como intervalo:
```sql
LEFT JOIN dbo.Posts AS p
    ON p.OwnerUserId = u.Id
   AND p.CreationDate >= '20090101' AND p.CreationDate < '20100101'
```

### 🔴 `top_users_2009.sql:12` · cardinality
`LEFT JOIN dbo.Comments AS c ON c.PostId = p.Id` é 1:N (`Comments.PostId` não é único: PK de `Comments` é `Id`, sem unique em `PostId`; o histograma mostra um post com ~271 comentários; o contrato descreve "juntar Comments a Posts multiplica as linhas do post"). Depois dele, `SUM(p.Score)` (linha 6) soma a pontuação de cada post uma vez por comentário, e `COUNT(p.Id)` (linha 8) conta comentários, não posts. `total_score` e `avg_score` saem inflados em proporção ao número de comentários, e a ordem do ranking (linha 17) muda. `total_comments` (linha 7) está certo.
**Sugestão:** agregar `Comments` por `PostId` antes do join, como em `top_users_2009_fixed.sql` (CTE `comment_counts` + `SUM(COALESCE(cc.comments, 0))`).

### 🟡 `top_users_2009.sql:8` · correctness
`SUM(p.Score) / COUNT(p.Id)` é divisão inteira em T-SQL (`Posts.Score` é `int`, `COUNT` devolve `int`): a média é truncada (ex.: 7/2 = 3). Com o filtro corrigido para preservar usuários sem post, `COUNT(p.Id) = 0` passa a dar erro de divisão por zero.
**Sugestão:** `CAST(SUM(p.Score) AS DECIMAL(18, 2)) / NULLIF(COUNT(DISTINCT p.Id), 0)`.

### 🟡 `top_users_2009.sql:16` · correctness
`GROUP BY u.DisplayName, u.Reputation` agrupa por nome, não pela chave `u.Id`: usuários diferentes com o mesmo nome e a mesma reputação viram uma linha só, somando posts e comentários. Evidência: o contrato `stackoverflow2010-engajamento` (draft) registra que `Users.DisplayName` não é único; nos dados, 8.535 pares (`DisplayName`, `Reputation`) se repetem, cobrindo 35.109 usuários.
**Sugestão:** `GROUP BY u.Id, u.DisplayName, u.Reputation` e devolver `u.Id` no `SELECT`.

### 🔵 `top_users_2009.sql:14` · SR005
Função aplicada à coluna no filtro (`YEAR(p.CreationDate)`): impede uso de índice/partição.
**Evidência:** hoje não há índice em `Posts.CreationDate` (só a PK em `Id`), então o impacto atual é nulo; o plano faz `Clustered Index Scan` de `Posts` (6,7 GB) de qualquer forma.
**Sugestão:** reescreva como intervalo sobre a coluna crua (`col >= x AND col < y`), como na sugestão do primeiro achado.

**Notas:**
- Custo: as duas queries varrem `Posts` inteira (6,7 GB, 3,73 mi linhas) e `Comments` inteira (1,3 GB), porque não há índice em `Posts.CreationDate`, `Posts.OwnerUserId` nem `Comments.PostId` (custo estimado: 930,7 na original, 740,9 na corrigida). Um índice como `Posts(CreationDate) INCLUDE (OwnerUserId, Score)` e outro em `Comments(PostId)` ficaria a cargo do humano (`sql-suggest-fix`), se a query rodar com frequência; os dados são estáticos (até 2010-12-31).
- Não confirmado nos dados (tabelas grandes, sem autorização para varrer): pelo histograma de `Posts.OwnerUserId`, ~101,9 mil posts têm `OwnerUserId = 0`, que não existe em `Users.Id`; nas duas queries eles somem do ranking, o que parece aceitável para um ranking de usuários.
- O usuário de sistema `Community` (`Users.Id = -1`) é dono de posts de comunidade e pode entrar no ranking das duas queries; não apontado por falta de evidência de que deva ser excluído.
- "Comentários recebidos" conta todos os comentários dos posts de 2009, inclusive os feitos em 2010; o cabeçalho não diz o contrário, então não foi apontado.
