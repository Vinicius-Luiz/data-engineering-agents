-- Origem: 004_Data_Analysis.ipynb (cÃ©lula 13)
-- Nome no notebook: SQL_111
-- Placeholder: __PARAM_1__ ({0}): valor de texto passado via .format()
-- Placeholder: PARAM_2 ({1}): fragmento SQL opcional (ex.: filtro AND ...), omitido
-- Placeholder: __PARAM_3__ ({2}): valor passado via .format()
-- Placeholder: __PARAM_4__ ({3}): valor passado via .format()
-- Placeholder: __PARAM_5__ ({4}): valor passado via .format()

SELECT PA_CBOCOD
     , DS_PA_CBOCOD
     , PA_PROC_ID
     , DS_PA_PROC_ID
     , QTD_PROC
     , RANK_PROC
  FROM (
        SELECT PA_CBOCOD
             , DS_PA_CBOCOD
             , PA_PROC_ID
             , DS_PA_PROC_ID
             , COUNT(1)       AS QTD_PROC
             , RANK() OVER (PARTITION BY PA_PROC_ID ORDER BY COUNT(1) DESC) AS RANK_PROC
          FROM VW_SIA
         WHERE PA_PROC_ID = '__PARAM_1__'
            /* PARAM_2: fragmento ({1}) */ -- FILTRO POR MUNICÍPIO
         GROUP BY PA_CBOCOD
                , DS_PA_CBOCOD
                , PA_PROC_ID
                , DS_PA_PROC_ID
        ORDER BY 5 DESC
        )
  WHERE RANK_PROC BETWEEN __PARAM_3__ AND __PARAM_4__
  LIMIT __PARAM_5__;
