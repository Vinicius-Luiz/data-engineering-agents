-- Taxa de conversão por campanha (SQL Server)
SELECT TOP 20
    campaign_id,
    SUM(converted) / COUNT(*) * 100 AS conversion_rate_pct
FROM dbo.campaign_visits
GROUP BY campaign_id
ORDER BY conversion_rate_pct DESC;
