-- Origem: 004_Data_Analysis.ipynb (cÃ©lula 19)
-- Nome no notebook: SQL_102

WITH TOP_10_ALTA_COMPLEXIDADE AS (
  SELECT PA_CBOCOD
       , DS_PA_CBOCOD
       , PA_NIVCPL
       , DS_PA_NIVCPL
       , COUNT(1) AS QUANTIDADE
    FROM VW_SIA
   WHERE PA_NIVCPL = 3
   GROUP BY PA_CBOCOD, DS_PA_CBOCOD, PA_NIVCPL, DS_PA_NIVCPL
   ORDER BY COUNT(1) DESC
   LIMIT 10
)

SELECT  S.PA_CBOCOD
      , S.DS_PA_CBOCOD
      , ROUND( (S.QT_NIVPL_0 / S.QT_PROC)*100, 2) AS PERC_NIVPL_0
      , ROUND( (S.QT_NIVPL_1 / S.QT_PROC)*100, 2) AS PERC_NIVPL_1
      , ROUND( (S.QT_NIVPL_2 / S.QT_PROC)*100, 2) AS PERC_NIVPL_2
      , ROUND( (S.QT_NIVPL_3 / S.QT_PROC)*100, 2) AS PERC_NIVPL_3
    FROM (
          SELECT S.PA_CBOCOD
              , S.DS_PA_CBOCOD
              , C.QT_PROC
              , SUM(DECODE(S.PA_NIVCPL, 0, 1, 0)) AS QT_NIVPL_0
              , SUM(DECODE(S.PA_NIVCPL, 1, 1, 0)) AS QT_NIVPL_1
              , SUM(DECODE(S.PA_NIVCPL, 2, 1, 0)) AS QT_NIVPL_2
              , SUM(DECODE(S.PA_NIVCPL, 3, 1, 0)) AS QT_NIVPL_3
            FROM VW_SIA S
            JOIN (
                SELECT PA_CBOCOD
                     , COUNT(1) AS QT_PROC
                  FROM VW_SIA
                 GROUP BY PA_CBOCOD
                ) AS C 
               ON C.PA_CBOCOD = S.PA_CBOCOD
            WHERE S.PA_CBOCOD IN (
                  SELECT A.PA_CBOCOD
                    FROM TOP_10_ALTA_COMPLEXIDADE A
          )
  GROUP BY S.PA_CBOCOD
         , S.DS_PA_CBOCOD
         , C.QT_PROC
         ) AS S
ORDER BY PERC_NIVPL_3 DESC;
