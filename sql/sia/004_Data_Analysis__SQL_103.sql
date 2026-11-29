-- Origem: 004_Data_Analysis.ipynb (cÃ©lula 23)
-- Nome no notebook: SQL_103

WITH TOP_5_COEF_VARIACAO AS (
       SELECT SSS.PA_CBOCOD
            , (AVG(DP_QTD_PROC) / AVG(MEDIA_QTD_PROC)) AS COEF_VARIACAO
         FROM (
              SELECT SS.PA_CBOCOD 
                   , SQRT(VARIANCE(SS.QTD_PROC)) AS DP_QTD_PROC
                   , AVG(SS.QTD_PROC)            AS MEDIA_QTD_PROC
                FROM (
                     SELECT S.PA_CBOCOD
                          , S.DS_PA_CBOCOD
                          , EXTRACT(MONTH FROM S.PA_CMP) AS MES
                          , COUNT(1)                     AS QTD_PROC
                       FROM VW_SIA S
                      WHERE 1=1
                        AND EXTRACT(YEAR FROM S.PA_CMP) NOT IN (2020, 2023)
                      GROUP BY S.PA_CBOCOD
                             , DS_PA_CBOCOD
                             , EXTRACT(MONTH FROM S.PA_CMP)
                     HAVING COUNT(1) > 100000
                     ) SS
              GROUP BY SS.PA_CBOCOD
              ) SSS
       GROUP BY SSS.PA_CBOCOD
       ORDER BY 2 DESC
       LIMIT 5
)

SELECT S.PA_CBOCOD
     , S.DS_PA_CBOCOD
     , EXTRACT(MONTH FROM S.PA_CMP) AS MES 
     , DATE_FORMAT(S.PA_CMP, 'MMM') AS MES_ABREV
     , COUNT(1) AS QTD_PROC
  FROM VW_SIA S
 WHERE 1=1
   AND EXISTS (
       SELECT 1
         FROM TOP_5_COEF_VARIACAO D
        WHERE D.PA_CBOCOD = S.PA_CBOCOD
   )
 GROUP BY S.PA_CBOCOD
        , S.DS_PA_CBOCOD
        , EXTRACT(MONTH FROM S.PA_CMP)
        , DATE_FORMAT(S.PA_CMP, 'MMM')
 ORDER BY 1 , 3;
