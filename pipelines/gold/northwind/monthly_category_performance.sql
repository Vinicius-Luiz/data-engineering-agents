-- Desempenho mensal por categoria, com todos os produtos (inclusive descontinuados), sem frete:
-- receita líquida, participação no mês, posição no ranking do mês, variação sobre o mês anterior e acumulado.
WITH vendas AS (
    SELECT
        date_trunc('month', o.order_date)::DATE                 AS mes,
        c.category_name                                         AS categoria,
        COUNT(DISTINCT o.order_id)                              AS total_pedidos,
        SUM(od.quantity)                                        AS unidades,
        SUM(od.unit_price * od.quantity * (1 - od.discount))    AS receita
    FROM orders o
    JOIN order_details od ON od.order_id = o.order_id
    JOIN products p       ON p.product_id = od.product_id
    JOIN categories c     ON c.category_id = p.category_id
    GROUP BY mes, categoria
),
grade AS (   -- toda categoria em todo mês: mês sem venda vale zero e a variação compara meses vizinhos
    SELECT m.mes, k.categoria
    FROM (SELECT DISTINCT mes FROM vendas) m
    CROSS JOIN (SELECT DISTINCT categoria FROM vendas) k
),
mensal AS (
    SELECT g.mes, g.categoria,
           COALESCE(v.total_pedidos, 0) AS total_pedidos,
           COALESCE(v.unidades, 0)      AS unidades,
           COALESCE(v.receita, 0)       AS receita
    FROM grade g
    LEFT JOIN vendas v ON v.mes = g.mes AND v.categoria = g.categoria
)
SELECT
    mes,
    categoria,
    total_pedidos,
    unidades,
    ROUND(receita::DECIMAL(12, 2), 2)                                                        AS receita_liquida,
    ROUND(100.0 * receita / NULLIF(SUM(receita) OVER (PARTITION BY mes), 0), 2)              AS pct_do_mes,
    RANK() OVER (PARTITION BY mes ORDER BY receita DESC)                                     AS posicao_no_mes,
    ROUND(100.0 * (receita / NULLIF(LAG(receita) OVER (PARTITION BY categoria ORDER BY mes), 0) - 1), 2) AS variacao_pct_mes_anterior,
    ROUND((SUM(receita) OVER (PARTITION BY categoria ORDER BY mes))::DECIMAL(14, 2), 2)      AS receita_acumulada
FROM mensal
ORDER BY mes, posicao_no_mes;
