-- Origem: 004_Data_Analysis.ipynb (cÃ©lula 28)
-- Nome no notebook: SQL_201
-- Placeholder: __PARAM_1__ ({0}): valor passado via .format()

SELECT *
  FROM (
          SELECT PA_UFMUN
               , DS_PA_UFMUN
               , PA_VALAPR
               , PERC_QTD
               , VALOR_PROC
               , RANK_PA_VALAPR
               , ROW_NUMBER() OVER (ORDER BY PERC_QTD DESC) AS RANK_PERC_QTD
          FROM (
               SELECT PA_UFMUN
                    , DS_PA_UFMUN
                    , PA_VALAPR
                    , PA_QTD
                    , ROUND( (PA_QTD / __PARAM_1__*100), 4)                AS PERC_QTD
                    , PA_VALAPR/PA_QTD                            AS VALOR_PROC
                    , ROW_NUMBER() OVER (ORDER BY PA_VALAPR DESC) AS RANK_PA_VALAPR
               FROM (
                    SELECT PA_UFMUN
                         , DS_PA_UFMUN
                         , COUNT(1)       AS PA_QTD
                         , SUM(PA_VALAPR) AS PA_VALAPR
                         FROM VW_SIA
                         GROUP BY PA_UFMUN
                              ,  DS_PA_UFMUN
                    )
               )
     );
