---
name: sql-explain-plan
description: Obtém e interpreta o plano de execução estimado de uma query no PostgreSQL ou SQL Server para explicar por que ela é lenta. Use quando o usuário perguntar sobre lentidão, custo ou plano de uma query específica.
---

# sql-explain-plan

Mostra **como** o banco pretende executar a query e aponta o gargalo. Por padrão, use o plano **estimado**: ele não executa a query.

## Passos

1. **Grave a query** num arquivo temporário (ex.: `$env:TEMP\plan.sql`). Se ela tiver parâmetros (`@p`, `:nome`, `$1`, `?`), troque por valores plausíveis e diga quais usou.
2. **Peça o plano estimado.**
   - PostgreSQL. Envolva a query:
     ```sql
     EXPLAIN (FORMAT TEXT, VERBOSE false, COSTS true) <query>;
     ```
   - SQL Server. O `SET` precisa de lote próprio:
     ```sql
     SET SHOWPLAN_TEXT ON
     GO
     <query>
     GO
     ```
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File tools/db.ps1 -Engine <pg|mssql> -Database <banco> -File $env:TEMP\plan.sql
   ```
3. **Plano real, só quando precisar e se a query for barata.**
   - PostgreSQL: `EXPLAIN (ANALYZE, BUFFERS) <query>`. Ele **executa** a query; o helper avisa.
   - SQL Server: use as estatísticas do Query Store (`db-monitor-queries`), não execute.
4. **Leia o plano**, de dentro para fora, e procure os sinais da tabela abaixo. No SQL Server, a primeira tabela da saída do `SHOWPLAN_TEXT` é o próprio texto da query: pule.
   - **Para comparar duas versões** (antes e depois de um ajuste), use o custo total estimado: no SQL Server, `SET SHOWPLAN_ALL ON` e a coluna `TotalSubtreeCost` da linha do `SELECT`; no PostgreSQL, o `cost=..` da primeira linha do `EXPLAIN`. O custo é uma unidade relativa do otimizador, não milissegundos.
5. **Cruze com o schema** (`db-explore-schema`): o índice que resolveria existe? A estatística da tabela está muito longe do volume real?

## Várias queries: checar se compilam (usado pelo `sql-review`)

Para uma pasta inteira, não leia planos: só descubra quais queries **não compilam**. O status vem do **código de saída** do `tools/db.ps1` (não confie no texto, que muda com o idioma do servidor). Uma query por arquivo, sem `GO` no meio.

```powershell
$pasta = 'pipelines/gold/<banco>'; $engine = 'pg'; $banco = '<banco>'      # engine: pg | mssql
foreach ($f in Get-ChildItem $pasta -Filter *.sql) {
  $sql = (Get-Content $f.FullName -Raw -Encoding UTF8).Trim().TrimEnd(';')
  $q = if ($engine -eq 'pg') { "EXPLAIN`n$sql;" } else { "SET SHOWPLAN_TEXT ON`r`nGO`r`n$sql`r`nGO" }
  $tmp = Join-Path $env:TEMP "compila_$($f.BaseName).sql"
  [IO.File]::WriteAllText($tmp, $q, (New-Object Text.UTF8Encoding $false))
  $txt = (powershell -NoProfile -ExecutionPolicy Bypass -File tools/db.ps1 -Engine $engine -Database $banco -File $tmp -MaxRows 3 2>&1 | ForEach-Object { "$_".Trim() }) -join ' '
  $ok = $LASTEXITCODE -eq 0; Remove-Item $tmp -ErrorAction SilentlyContinue
  if ($ok) { "{0,-34} compila" -f $f.Name; continue }
  $msg = if ($txt -match '(?:ERRO|ERROR):\s*(.+?)(?:\s+No (?:C:|linha)|\s+At line|\s+\+ |$)') { $Matches[1] }
         elseif ($txt -match '(?:Msg|Mensagem) \d+,.*?(?:Linha|Line) \d+\s+(.+?)(?:\s+No (?:C:|linha)|\s+At line|$)') { $Matches[1] } else { $txt }
  "{0,-34} NAO COMPILA: {1}" -f $f.Name, $msg
}
```

- **Linha do erro:** o PostgreSQL informa a linha do arquivo temporário. Subtraia 1 (a linha do `EXPLAIN`). O SQL Server informa a linha dentro do lote, que já é a linha da query.
- **Idioma:** as mensagens vêm no idioma do servidor (ex.: pt-BR, "não existe a função"). Cite como vieram.
- Para pedir o plano completo de uma query que compila, use os passos acima.

## Sinais de alerta

| No plano | Significa | Direção da correção |
|---|---|---|
| `Seq Scan` / `Clustered Index Scan` / `Table Scan` em tabela grande, com filtro seletivo | Falta índice, ou o filtro não é sargable (função na coluna, SR005) | Índice na coluna do filtro, ou reescrever o filtro |
| `Nested Loop` com lado externo grande | Join que deveria ser hash/merge; estimativa ruim | Atualizar estatísticas; índice na chave de join |
| Estimativa (`rows=`) muito diferente do real (com `ANALYZE`) | Estatísticas velhas ou correlação entre colunas | `ANALYZE` / `UPDATE STATISTICS` (o humano executa) |
| `Sort` / `Hash` com spill (`external merge`, `Disk:`) | Memória insuficiente para a operação | Reduzir linhas antes; índice que já entregue ordenado |
| `Key Lookup` / `RID Lookup` repetido | Índice não cobre as colunas do `SELECT` | Índice com `INCLUDE` |
| `Filter` depois de um join grande | Filtro aplicado tarde | Filtrar antes, numa CTE ou subquery |
| Varredura repetida da mesma tabela | CTE ou subquery recalculada | Materializar uma vez, ou reescrever |

## Saída

```markdown
## Plano: <nome da query> (<engine>, estimado | real)
**Gargalo:** <operador> em <tabela> (custo X de Y no total)
**Por quê:** 1 a 3 frases ligando o plano ao SQL (linha N) e ao schema.
**Próximo passo:** `sql-suggest-fix` com <direção>, ou "o plano está adequado".
```

Não cole o plano inteiro na resposta. Cite só as 3 a 6 linhas que importam.
