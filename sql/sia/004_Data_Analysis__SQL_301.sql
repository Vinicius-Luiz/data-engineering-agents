-- Origem: 004_Data_Analysis.ipynb (cÃ©lula 64)
-- Nome no notebook: SQL_301
-- Placeholder: __PARAM_1__ ({0}): valor passado via .format()
-- Placeholder: __PARAM_2__ ({1}): valor passado via .format()
-- Placeholder: __PARAM_3__ ({2}): valor passado via .format()

SELECT PA_UFMUN
     , DS_PA_UFMUN
     , ROUND( (SUM(DIF_0) / COUNT(1))*100, 2) AS DIF_0
     , ROUND( (SUM(DIF_1) / COUNT(1))*100, 2) AS DIF_1
     , ROUND( (SUM(DIF_9) / COUNT(1))*100, 2) AS DIF_9
 FROM  (
        SELECT PA_UFMUN
             , DS_PA_UFMUN
             , DECODE(__PARAM_1__, 0, 1, 0) AS DIF_0
             , DECODE(__PARAM_2__, 1, 1, 0) AS DIF_1
             , DECODE(__PARAM_3__, 9, 1, 0) AS DIF_9
        FROM VW_SIA
        )
 GROUP BY PA_UFMUN
        , DS_PA_UFMUN
 ORDER BY 4 DESC
 LIMIT 5;
