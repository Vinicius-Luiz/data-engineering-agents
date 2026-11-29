-- Origem: 004_Data_Analysis.ipynb (cÃ©lula 34)
-- Nome no notebook: SQL_202

SELECT PA_UFMUN
     , DS_PA_UFMUN
     , PA_QTD
     , PA_VALAPR
  FROM (
        SELECT PA_UFMUN
             , DS_PA_UFMUN
             , COUNT(1)       AS PA_QTD
             , SUM(PA_VALAPR) AS PA_VALAPR
          FROM VW_SIA
         GROUP BY  PA_UFMUN
                 , DS_PA_UFMUN
        );
