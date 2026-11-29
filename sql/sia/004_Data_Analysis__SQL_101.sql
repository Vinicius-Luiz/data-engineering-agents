-- Origem: 004_Data_Analysis.ipynb (cÃ©lula 11)
-- Nome no notebook: SQL_101

SELECT PA_CBOCOD
     , DS_PA_CBOCOD
     , COUNT(PA_PROC_ID) AS QTD_PROC_REALIZADOS
  FROM (
       SELECT DISTINCT 
              PA_CBOCOD
            , DS_PA_CBOCOD
            , PA_PROC_ID
            , DS_PA_PROC_ID
         FROM VW_SIA
       )
 GROUP BY PA_CBOCOD
        , DS_PA_CBOCOD
 ORDER BY COUNT(PA_PROC_ID) DESC;
