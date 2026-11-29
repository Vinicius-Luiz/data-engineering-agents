-- Origem: 004_Data_Analysis.ipynb (cÃ©lula 56)
-- Nome no notebook: SQL_213
-- Placeholder: __PARAM_1__ ({0}): valor de texto passado via .format()
-- Placeholder: PARAM_2 ({1}): fragmento SQL opcional (ex.: filtro AND ...), omitido
-- Placeholder: PARAM_3 ({2}): fragmento SQL opcional (ex.: filtro AND ...), omitido
-- Placeholder: __PARAM_4__ ({3}): valor passado via .format()

SELECT PA_PROC_ID
     , DS_PA_PROC_ID
     , PA_UFMUN
     , DS_PA_UFMUN
     , COUNT(1)       AS QTD_PROC
     , SUM(PA_VALAPR) AS VALAPR
  FROM VW_SIA
 WHERE 1=1
    AND PA_PROC_ID = '__PARAM_1__'
    /* PARAM_2: fragmento ({1}) */ -- SELECTED_UFMUN
    /* PARAM_3: fragmento ({2}) */ -- IGNORE_UFMUN
 GROUP BY PA_UFMUN
        , DS_PA_UFMUN
        , PA_PROC_ID
        , DS_PA_PROC_ID
 ORDER BY 5 DESC
 LIMIT __PARAM_4__;
