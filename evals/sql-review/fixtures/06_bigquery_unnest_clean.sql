-- Último evento de cada sessão, com as tags desaninhadas (BigQuery)
WITH sessions AS (
    SELECT
        session_id,
        user_id,
        event_ts,
        tags
    FROM `proj.analytics.events`
    WHERE event_date BETWEEN DATE '2024-01-01' AND DATE '2024-01-31'
    QUALIFY ROW_NUMBER() OVER (PARTITION BY session_id ORDER BY event_ts DESC) = 1
)
SELECT
    s.session_id,
    s.user_id,
    s.event_ts,
    tag
FROM sessions AS s, UNNEST(s.tags) AS tag;
