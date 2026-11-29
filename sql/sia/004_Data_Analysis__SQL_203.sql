-- Origem: 004_Data_Analysis.ipynb (cÃ©lula 55)
-- Nome no notebook: SQL_203
-- Placeholder: PARAM_1 ({0}): fragmento SQL opcional (ex.: filtro AND ...), omitido
-- Placeholder: PARAM_2 ({1}): fragmento SQL opcional (ex.: filtro AND ...), omitido
-- Placeholder: PARAM_3 ({2}): fragmento SQL opcional (ex.: filtro AND ...), omitido
-- Placeholder: __PARAM_4__ ({3}): valor passado via .format()
-- Placeholder: __PARAM_5__ ({4}): valor passado via .format()

SELECT PA_PROC_ID
     , DS_PA_PROC_ID
     , COUNT(1)                 AS QTD_PROC
     , AVG(PA_VALAPR)           AS MEDIA_VALAPR
     , COUNT(DISTINCT PA_UFMUN) AS QTD_UFMUN
  FROM VW_SIA
 WHERE 1=1
       /* PARAM_1: fragmento ({0}) */ -- SELECTED_PROC
       /* PARAM_2: fragmento ({1}) */ -- SELECTED_UFMUN
       /* PARAM_3: fragmento ({2}) */ -- IGNORE_UFMUN
 GROUP BY PA_PROC_ID
        , DS_PA_PROC_ID
 HAVING COUNT(DISTINCT PA_UFMUN) >= __PARAM_4__
 ORDER BY 4 DESC
 LIMIT __PARAM_5__;
