-- Ranking de usuários mais engajados em 2009: pontuação dos posts e comentários recebidos.
-- Usuários sem nenhum post também devem aparecer.
SELECT TOP 20
    u.DisplayName,
    u.Reputation,
    SUM(p.Score)          AS total_score,
    COUNT(c.Id)           AS total_comments,
    SUM(p.Score) / COUNT(p.Id) AS avg_score
FROM dbo.Users AS u
LEFT JOIN dbo.Posts AS p
    ON p.OwnerUserId = u.Id
LEFT JOIN dbo.Comments AS c
    ON c.PostId = p.Id
WHERE YEAR(p.CreationDate) = 2009
GROUP BY u.DisplayName, u.Reputation
ORDER BY total_score DESC;
