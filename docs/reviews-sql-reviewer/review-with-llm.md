## SQL Reviewer

**17** arquivo(s) revisado(s) · 🔴 5 erro(s) · 🟡 18 aviso(s) · 🔵 8 info

### 🟡 `sql/sia/004_Data_Analysis__SQL_101.sql:8` · LLM-correctness · correctness (LLM)

O DISTINCT inclui DS_PA_PROC_ID (linha 12), mas essa coluna não é usada no SELECT externo nem no GROUP BY. Se um mesmo PA_PROC_ID tiver mais de uma descrição em VW_SIA (variação de cadastro ao longo do tempo), o DISTINCT não deduplica e o COUNT(PA_PROC_ID) infla a contagem de procedimentos realizados.

**Sugestão:** Remova DS_PA_PROC_ID da subquery, já que não é usada: `SELECT DISTINCT PA_CBOCOD, DS_PA_CBOCOD, PA_PROC_ID FROM VW_SIA`. Se a intenção era contar procedimentos distintos por CBO, considere `COUNT(DISTINCT PA_PROC_ID)` diretamente.

### 🔴 `sql/sia/004_Data_Analysis__SQL_102.sql:19` · LLM-correctness · correctness (LLM)

Divisão inteira: QT_NIVPL_0 e QT_PROC são contagens inteiras, então em dialetos ANSI (Postgres, SQL Server, etc.) a divisão trunca para 0 antes do ROUND, e todos os percentuais saem 0.00 (exceto quando o numerador iguala o denominador). O DECODE também é Oracle-específico, o que conflita com o dialeto genérico declarado.

**Sugestão:** Force a divisão decimal e troque DECODE por CASE: ROUND( (S.QT_NIVPL_0 * 100.0) / NULLIF(S.QT_PROC, 0), 2) AS PERC_NIVPL_0. Aplique o mesmo padrão às demais colunas e use SUM(CASE WHEN S.PA_NIVCPL = 0 THEN 1 ELSE 0 END) no lugar de DECODE.

### 🟡 `sql/sia/004_Data_Analysis__SQL_102.sql:32` · LLM-performance · performance (LLM)

A subquery C recalcula COUNT(1) por PA_CBOCOD sobre a VW_SIA inteira, sem nenhum filtro, apenas para obter o denominador dos 10 CBOs já selecionados na CTE. Isso varre a view completa uma segunda vez (a CTE já varreu uma vez) e o resultado é descartado para todos os demais CBOs.

**Sugestão:** Restrinja a subquery aos CBOs de interesse, por exemplo adicionando WHERE PA_CBOCOD IN (SELECT PA_CBOCOD FROM TOP_10_ALTA_COMPLEXIDADE) dentro da subquery C, ou calcule QT_PROC com uma window function sobre o mesmo scan: COUNT(1) OVER (PARTITION BY S.PA_CBOCOD) AS QT_PROC.

### 🔵 `sql/sia/004_Data_Analysis__SQL_102.sql:39` · LLM-readability · readability (LLM)

O filtro IN (SELECT A.PA_CBOCOD FROM TOP_10_ALTA_COMPLEXIDADE A) poderia ser um JOIN direto com a CTE, o que deixa a intenção mais clara e evita que o otimizador trate a CTE como subquery semi-join separada.

**Sugestão:** Troque por: JOIN TOP_10_ALTA_COMPLEXIDADE A ON A.PA_CBOCOD = S.PA_CBOCOD, removendo o WHERE ... IN correspondente.

### 🟡 `sql/sia/004_Data_Analysis__SQL_102.sql:43` · LLM-correctness · correctness (LLM)

O GROUP BY inclui DS_PA_CBOCOD, mas a subquery C agrupa apenas por PA_CBOCOD. Se um mesmo PA_CBOCOD tiver mais de uma descrição em DS_PA_CBOCOD, o join 1:N multiplica as linhas e QT_PROC é somado várias vezes, inflando o denominador e distorcendo todos os percentuais. O mesmo risco existe na CTE, onde o GROUP BY por PA_CBOCOD + DS_PA_CBOCOD pode gerar mais de uma linha por CBO e o LIMIT 10 escolher descrições diferentes do mesmo código.

**Sugestão:** Confirme se PA_CBOCOD é único em relação a DS_PA_CBOCOD. Se não for, defina qual descrição usar (ex.: MAX(DS_PA_CBOCOD)) e agrupe apenas por PA_CBOCOD na CTE e na subquery externa, garantindo granularidade 1:1 no join.

### 🔴 `sql/sia/004_Data_Analysis__SQL_103.sql:6` · LLM-correctness · correctness (LLM)

O coeficiente de variação está calculado como AVG(DP_QTD_PROC) / AVG(MEDIA_QTD_PROC), ou seja, média dos desvios-padrão dividida pela média das médias. O CV correto é DP / média, e aqui o desvio-padrão já é uma agregação por PA_CBOCOD (linha 9), então a média dele na linha 6 distorce o valor. Além disso, o CV deveria ser calculado sobre a série mensal de QTD_PROC, não sobre médias de médias.

**Sugestão:** Calcule o CV diretamente a partir da série mensal: `STDDEV(SS.QTD_PROC) / AVG(SS.QTD_PROC)` (ou `SQRT(VARIANCE(...)) / AVG(...)`) por PA_CBOCOD, sem o AVG externo. Ex.: `SELECT PA_CBOCOD, STDDEV(QTD_PROC)/AVG(QTD_PROC) AS COEF_VARIACAO FROM (...) GROUP BY PA_CBOCOD`.

### 🟡 `sql/sia/004_Data_Analysis__SQL_103.sql:18` · LLM-correctness · correctness (LLM)

O filtro `EXTRACT(YEAR FROM S.PA_CMP) NOT IN (2020, 2023)` aplica-se apenas à CTE TOP_5_COEF_VARIACAO. A query principal (linhas 31-47) não repete esse filtro, então os anos 2020 e 2023 aparecem no resultado final para os CBOs selecionados, misturando períodos que foram deliberadamente excluídos do cálculo do CV. Isso gera inconsistência entre o ranking e o detalhamento.

**Sugestão:** Replique o filtro de anos na query principal: `WHERE EXTRACT(YEAR FROM S.PA_CMP) NOT IN (2020, 2023) AND EXISTS (...)`.

### 🔵 `sql/sia/004_Data_Analysis__SQL_103.sql:20` · LLM-readability · readability (LLM)

O GROUP BY da subquery interna usa `DS_PA_CBOCOD` sem qualificador enquanto as demais colunas são qualificadas com `S.`. Funciona, mas quebra o padrão e dificulta leitura em query com múltiplos níveis de aninhamento.

**Sugestão:** Qualifique como `S.DS_PA_CBOCOD` para manter consistência.

### 🟡 `sql/sia/004_Data_Analysis__SQL_103.sql:22` · LLM-correctness · correctness (LLM)

O `HAVING COUNT(1) > 100000` filtra meses com mais de 100 mil procedimentos antes de calcular o desvio-padrão. Isso remove meses de baixa atividade da série e subestima a variabilidade, enviesando o CV para baixo justamente nos CBOs com sazonalidade. O número mágico 100000 também não tem explicação.

**Sugestão:** Se a intenção é remover ruído de meses com poucos registros, documente o limiar em comentário e considere um valor relativo (ex.: meses com pelo menos X% da média do CBO). Caso contrário, remova o HAVING para calcular o CV sobre a série completa.

### 🟡 `sql/sia/004_Data_Analysis__SQL_103.sql:34` · LLM-correctness · correctness (LLM)

`DATE_FORMAT(S.PA_CMP, 'MMM')` é sintaxe MySQL e não ANSI. Em dialeto genérico (Postgres, Oracle, etc.) essa função não existe ou tem semântica diferente, e o GROUP BY da linha 46 depende dela. Além disso, o formato 'MMM' retorna a abreviação no locale do servidor, o que pode variar.

**Sugestão:** Use uma expressão portável, por exemplo `TO_CHAR(S.PA_CMP, 'Mon')` (Postgres/Oracle) ou derive a abreviação a partir do mês numérico com um CASE. Ajuste também o GROUP BY para a mesma expressão.

### 🟡 `sql/sia/004_Data_Analysis__SQL_103.sql:36` · LLM-performance · performance (LLM)

A query principal varre VW_SIA inteira sem filtro de data/partição, agregando todos os anos disponíveis. Como a CTE já restringe a 5 CBOs, o EXISTS reduz cardinalidade mas ainda exige full scan da view para o GROUP BY. Em tabelas de fatos isso costuma ser custoso.

**Sugestão:** Adicione filtro de período na query principal (ex.: `AND S.PA_CMP >= DATE '2021-01-01'`) alinhado ao recorte da CTE, e considere materializar a lista de CBOs em uma CTE separada para permitir pushdown do filtro.

### 🟡 `sql/sia/004_Data_Analysis__SQL_111.sql:21` · LLM-correctness · correctness (LLM)

O RANK() é calculado com PARTITION BY PA_PROC_ID, mas o WHERE da linha 23 já fixa PA_PROC_ID = '__PARAM_1__'. A partição tem sempre uma única chave, então o RANK() é equivalente a ROW_NUMBER() sobre o conjunto inteiro — o que provavelmente não é a intenção (ranking de CBOs dentro de um procedimento). Além disso, o GROUP BY inclui DS_PA_CBOCOD e DS_PA_PROC_ID, então duas linhas com mesmo PA_CBOCOD mas descrições diferentes (dado sujo) contam como CBOs distintos no ranking.

**Sugestão:** Se a intenção é ranquear CBOs dentro do procedimento, particione pela coluna que identifica o grupo (ex.: PARTITION BY PA_PROC_ID) e agrupe apenas pelas chaves, não pelas descrições: GROUP BY PA_CBOCOD, PA_PROC_ID e traga DS_* via MAX() ou join com tabela de domínio. Se o ranking é global mesmo, use ROW_NUMBER() para deixar a intenção explícita.

### 🟡 `sql/sia/004_Data_Analysis__SQL_111.sql:24` · LLM-security · security (LLM)

O comentário indica que PARAM_2 é um fragmento SQL injetado via .format() ('fragmento SQL opcional (ex.: filtro AND ...)'). Isso é concatenação de SQL controlada por string, com risco direto de SQL injection se o fragmento vier de entrada do usuário ou de configuração não confiável.

**Sugestão:** Substitua o fragmento por parâmetros vinculados (bind variables). Ex.: WHERE PA_PROC_ID = :proc_id AND (:municipio IS NULL OR MUNICIPIO = :municipio). Se o fragmento for realmente dinâmico, valide-o contra uma whitelist de colunas/operadores antes de concatenar.

### 🔵 `sql/sia/004_Data_Analysis__SQL_111.sql:29` · SR004 · performance (regra)

ORDER BY dentro de subquery/CTE sem LIMIT: a maioria dos bancos não garante essa ordem no resultado final, então o custo da ordenação é desperdiçado.

**Sugestão:** Remova o ORDER BY interno e ordene só na query externa (ou adicione LIMIT, se for um top-N).

### 🟡 `sql/sia/004_Data_Analysis__SQL_111.sql:31` · LLM-correctness · correctness (LLM)

O filtro RANK_PROC BETWEEN __PARAM_3__ AND __PARAM_4__ é aplicado fora da subquery, mas o RANK() foi calculado sobre todas as linhas. Se os parâmetros vierem como texto (o cabeçalho diz que são passados via .format()), a comparação pode ser lexicográfica em alguns bancos ('10' BETWEEN '1' AND '2' é verdadeiro), retornando linhas erradas. Além disso, o LIMIT __PARAM_5__ é aplicado depois do filtro de rank, o que é correto, mas o BETWEEN com parâmetros textuais é frágil.

**Sugestão:** Garanta que os parâmetros sejam numéricos antes de entrar na query (cast explícito ou validação no Python). Ex.: WHERE RANK_PROC BETWEEN CAST(__PARAM_3__ AS INTEGER) AND CAST(__PARAM_4__ AS INTEGER).

### 🟡 `sql/sia/004_Data_Analysis__SQL_201.sql:5` · SR001 · maintainability (regra)

SELECT * traz todas as colunas: quebra silenciosamente quando a tabela de origem muda e, em warehouses colunares, lê (e cobra) colunas que ninguém usa.

**Sugestão:** Liste explicitamente as colunas necessárias.

### 🟡 `sql/sia/004_Data_Analysis__SQL_201.sql:13` · LLM-correctness · correctness (LLM)

`ROW_NUMBER() OVER (ORDER BY PERC_QTD DESC)` roda sobre o resultado já agregado por (PA_UFMUN, DS_PA_UFMUN). Como PERC_QTD é proporcional a PA_QTD dentro do mesmo grupo, empates são comuns e a ordem entre eles é não determinística — o ranking muda entre execuções. O mesmo vale para RANK_PA_VALAPR na linha 21.

**Sugestão:** Adicione um critério de desempate estável, por exemplo `ROW_NUMBER() OVER (ORDER BY PERC_QTD DESC, PA_UFMUN)` e `ROW_NUMBER() OVER (ORDER BY PA_VALAPR DESC, PA_UFMUN)`.

### 🔴 `sql/sia/004_Data_Analysis__SQL_201.sql:19` · LLM-correctness · correctness (LLM)

`PA_QTD / __PARAM_1__*100` é avaliado da esquerda para a direita: primeiro divide PA_QTD pelo parâmetro e só depois multiplica por 100. Se `__PARAM_1__` for o total de linhas (denominador do percentual), o resultado fica 100x maior que o esperado. Além disso, se ambos forem inteiros, a divisão é inteira e trunca antes de multiplicar.

**Sugestão:** Force a ordem e o tipo decimal: `ROUND(PA_QTD * 100.0 / __PARAM_1__, 4) AS PERC_QTD`.

### 🟡 `sql/sia/004_Data_Analysis__SQL_201.sql:19` · LLM-security · security (LLM)

`__PARAM_1__` é substituído via `.format()` (indicado no cabeçalho do arquivo), ou seja, o valor é concatenado no texto do SQL. Se o parâmetro vier de entrada do usuário, há risco de SQL injection e de erro de sintaxe quando o valor não é numérico.

**Sugestão:** Use parâmetros vinculados (bind) em vez de `.format()`, ex.: `ROUND(PA_QTD * 100.0 / :total, 4)` com o valor passado como parâmetro na chamada.

### 🔴 `sql/sia/004_Data_Analysis__SQL_201.sql:20` · LLM-correctness · correctness (LLM)

`PA_VALAPR/PA_QTD` divide dois inteiros (SUM e COUNT). Em SQL ANSI a divisão inteira trunca o resultado, então VALOR_PROC perde a parte fracionária. Também não há proteção contra PA_QTD = 0 (divisão por zero), embora aqui PA_QTD venha de COUNT(1) agrupado e seja sempre >= 1.

**Sugestão:** Converta um dos operandos para decimal: `CAST(PA_VALAPR AS DECIMAL(18,4)) / PA_QTD AS VALOR_PROC` (ou `PA_VALAPR * 1.0 / PA_QTD`).

### 🟡 `sql/sia/004_Data_Analysis__SQL_201.sql:27` · LLM-performance · performance (LLM)

A agregação lê VW_SIA inteira sem nenhum filtro de data/partição. Em uma view de fatos (SIA) isso tende a varrer a tabela toda a cada execução, com custo crescente conforme o histórico aumenta.

**Sugestão:** Se a análise é sobre um período, filtre antes de agregar, ex.: `WHERE DT_COMPETENCIA BETWEEN :data_ini AND :data_fim` (ajuste o nome da coluna de data). Se realmente precisa do histórico completo, documente isso em comentário.

### 🔵 `sql/sia/004_Data_Analysis__SQL_202.sql:8` · LLM-readability · readability (LLM)

A subquery externa não faz nada: apenas projeta as mesmas colunas já produzidas pelo GROUP BY interno, sem filtro, ordenação ou limite. É um wrapper desnecessário que só atrapalha a leitura.

**Sugestão:** Remova o SELECT externo e mantenha apenas a agregação:

SELECT PA_UFMUN
     , DS_PA_UFMUN
     , COUNT(1)       AS PA_QTD
     , SUM(PA_VALAPR) AS PA_VALAPR
  FROM VW_SIA
 GROUP BY PA_UFMUN
        , DS_PA_UFMUN;

### 🔵 `sql/sia/004_Data_Analysis__SQL_202.sql:12` · LLM-null-handling · null-handling (LLM)

SUM(PA_VALAPR) ignora NULLs; se todas as linhas de um grupo tiverem PA_VALAPR nulo, o resultado será NULL em vez de 0. Se o consumidor espera zero, o valor sai errado.

**Sugestão:** Se zero for o esperado para grupos sem valor, use COALESCE:

COALESCE(SUM(PA_VALAPR), 0) AS PA_VALAPR

### 🟡 `sql/sia/004_Data_Analysis__SQL_203.sql:12` · LLM-null-handling · null-handling (LLM)

AVG(PA_VALAPR) ignora linhas com PA_VALAPR NULL, mas COUNT(1) na linha 11 as conta. Assim QTD_PROC e MEDIA_VALAPR têm denominadores diferentes e a média não corresponde ao total de procedimentos agrupados.

**Sugestão:** Se a média deve refletir todos os procedimentos, use AVG(COALESCE(PA_VALAPR, 0)) ou exponha a contagem usada: AVG(PA_VALAPR) AS MEDIA_VALAPR, COUNT(PA_VALAPR) AS QTD_VALAPR_PREENCHIDO.

### 🔵 `sql/sia/004_Data_Analysis__SQL_203.sql:22` · LLM-readability · readability (LLM)

ORDER BY 4 DESC depende da posição da coluna QTD_UFMUN na lista de SELECT; qualquer reordenação das colunas quebra silenciosamente a ordenação.

**Sugestão:** Use o nome da coluna: ORDER BY QTD_UFMUN DESC.

### 🟡 `sql/sia/004_Data_Analysis__SQL_213.sql:16` · LLM-security · security (LLM)

O valor de __PARAM_1__ é interpolado diretamente na string SQL via .format() (conforme comentário da linha 3), sem parametrização. Além de risco de injection, um valor com aspas quebra a query. O mesmo vale para __PARAM_4__ na linha 24.

**Sugestão:** Use parâmetros vinculados (bind parameters) do driver em vez de .format(): `AND PA_PROC_ID = :param_1` e `LIMIT :param_4`, passando os valores na chamada. Se o fragmento opcional (PARAM_2/PARAM_3) precisar ser dinâmico, valide-o contra uma lista fechada de cláusulas permitidas em vez de concatenar texto arbitrário.

### 🔵 `sql/sia/004_Data_Analysis__SQL_213.sql:23` · LLM-readability · readability (LLM)

ORDER BY 5 DESC refere-se à posição da coluna na lista de SELECT (VALAPR). Se a ordem das colunas do SELECT mudar, o ORDER BY passa a ordenar por outra coluna silenciosamente.

**Sugestão:** Use o alias explícito: `ORDER BY VALAPR DESC`.

### 🔴 `sql/sia/004_Data_Analysis__SQL_301.sql:9` · LLM-correctness · correctness (LLM)

A divisão SUM(DIF_0) / COUNT(1) é feita entre dois inteiros. Em SQL ANSI (e na maioria dos dialetos, incluindo Oracle e Postgres), divisão inteira trunca o resultado para 0 antes do ROUND, então qualquer percentual menor que 100% vira 0.00. O *100 depois não recupera a fração perdida.

**Sugestão:** Force a divisão em ponto flutuante, por exemplo: ROUND(SUM(DIF_0) * 100.0 / COUNT(1), 2) AS DIF_0 (idem para DIF_1 e DIF_9).

### 🟡 `sql/sia/004_Data_Analysis__SQL_301.sql:15` · LLM-security · security (LLM)

Os placeholders __PARAM_1__/__PARAM_2__/__PARAM_3__ são interpolados via .format() no notebook (conforme o cabeçalho). Se esses valores vierem de entrada do usuário, há risco de SQL injection; mesmo sendo inteiros esperados, a query não valida o tipo.

**Sugestão:** Use bind parameters (ex.: DECODE(:param1, 0, 1, 0)) em vez de interpolação de string, ou valide/cast os valores para inteiro antes do .format().

### 🔵 `sql/sia/004_Data_Analysis__SQL_301.sql:22` · LLM-readability · readability (LLM)

ORDER BY 4 DESC refere-se à coluna DIF_9 por posição, o que é frágil: qualquer reordenação do SELECT muda silenciosamente o critério de ordenação. Além disso, o LIMIT 5 sem desempate explícito pode retornar linhas diferentes entre execuções quando há empates em DIF_9.

**Sugestão:** Use o alias: ORDER BY DIF_9 DESC, PA_UFMUN (adicione uma chave de desempate determinística).

### 🟡 `sql/sia/004_Data_Analysis__SQL_DS_NULL.sql:4` · LLM-performance · performance (LLM)

A mesma view VW_SIA é varrida 5 vezes (uma por bloco do UNION ALL), uma vez para cada coluna. Se a view for pesada (joins, agregações), o custo é multiplicado por 5 sem necessidade — dá para obter as 5 contagens em uma única passada.

**Sugestão:** Substituir por uma única agregação condicional:

SELECT 'DS_PA_UFMUN'   AS COLUNA, COUNT(*) FILTER (WHERE DS_PA_UFMUN   IS NULL) AS QT_NULL FROM VW_SIA
UNION ALL SELECT 'DS_PA_NIVCPL',  COUNT(*) FILTER (WHERE DS_PA_NIVCPL  IS NULL) FROM VW_SIA ...

ou, melhor ainda, uma única varredura:

SELECT
  COUNT(*) FILTER (WHERE DS_PA_UFMUN    IS NULL) AS DS_PA_UFMUN,
  COUNT(*) FILTER (WHERE DS_PA_NIVCPL   IS NULL) AS DS_PA_NIVCPL,
  COUNT(*) FILTER (WHERE DS_PA_CBOCOD   IS NULL) AS DS_PA_CBOCOD,
  COUNT(*) FILTER (WHERE DS_PA_PROC_ID  IS NULL) AS DS_PA_PROC_ID,
  COUNT(*) FILTER (WHERE DS_PA_G_PROC_ID IS NULL) AS DS_PA_G_PROC_ID,
  COUNT(*) FILTER (WHERE DS_PA_SG_PROC_ID IS NULL) AS DS_PA_SG_PROC_ID
FROM VW_SIA;

(Se o dialeto não suportar FILTER, usar SUM(CASE WHEN col IS NULL THEN 1 ELSE 0 END).)


<sub>modo: workflow · dialeto: genérico · provedor: deepseek · modelo: deepseek-chat · tokens: 33404</sub>
