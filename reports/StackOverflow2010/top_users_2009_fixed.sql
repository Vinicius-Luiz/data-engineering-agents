-- Versão corrigida (sql-suggest-fix). Comentários são contados por post ANTES do join (sem fan-out),
-- Posts é lida uma única vez, e o filtro de 2009 fica no lado dos posts, preservando usuários sem post.
WITH comment_counts AS (
    SELECT PostId, COUNT(*) AS comments
    FROM dbo.Comments
    GROUP BY PostId
),
post_stats AS (
    SELECT p.OwnerUserId,
           SUM(p.Score)                    AS total_score,
           COUNT(*)                        AS posts,
           SUM(COALESCE(cc.comments, 0))   AS total_comments
    FROM dbo.Posts AS p
    LEFT JOIN comment_counts AS cc
        ON cc.PostId = p.Id
    WHERE p.CreationDate >= '20090101' AND p.CreationDate < '20100101'
    GROUP BY p.OwnerUserId
)
SELECT TOP 20
    u.Id,
    u.DisplayName,
    u.Reputation,
    COALESCE(ps.total_score, 0)    AS total_score,
    COALESCE(ps.total_comments, 0) AS total_comments,
    CAST(ps.total_score AS DECIMAL(18, 2)) / NULLIF(ps.posts, 0) AS avg_score
FROM dbo.Users AS u
LEFT JOIN post_stats AS ps
    ON ps.OwnerUserId = u.Id
ORDER BY total_score DESC;
