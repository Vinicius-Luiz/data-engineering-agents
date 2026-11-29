-- Origem: 004_Data_Analysis.ipynb (cÃ©lula 10)
-- Nome no notebook: inline_01

SELECT PA_CBOCOD, DS_PA_CBOCOD
               FROM VW_SIA
              WHERE 1=1
                AND DS_PA_CBOCOD IS NULL
                AND PA_CBOCOD IS NOT NULL;
