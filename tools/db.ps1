<#
.SYNOPSIS
  Executa uma consulta SOMENTE LEITURA no PostgreSQL ou SQL Server local, usando as credenciais do .env.

.DESCRIPTION
  Usado pelas skills (.claude/skills/db-*). Faz três coisas que o LLM não deveria improvisar:
    1. carrega o .env da raiz do projeto, sem imprimir nada dele;
    2. recusa qualquer comando que não seja leitura (defesa em profundidade: o principal
       é o usuário read-only do banco, veja setup/);
    3. limita a saída a -MaxRows linhas, para não gastar tokens à toa.

.EXAMPLE
  pwsh tools/db.ps1 -Engine pg -Query "SELECT current_database()"
  powershell -File tools/db.ps1 -Engine mssql -Database AdventureWorks2025 -File consulta.sql
#>
param(
    [Parameter(Mandatory)][ValidateSet('pg', 'mssql')][string]$Engine,
    [string]$Query,
    [string]$File,
    [string]$Database,
    [int]$MaxRows = 200,
    [int]$TimeoutSeconds = 30
)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8

# --- 1. .env -----------------------------------------------------------------
$envFile = Join-Path (Split-Path $PSScriptRoot -Parent) '.env'
if (Test-Path $envFile) {
    foreach ($line in Get-Content $envFile -Encoding UTF8) {
        if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$') {
            $name, $value = $Matches[1], $Matches[2]
            if ($value -match '^"(.*)"$' -or $value -match "^'(.*)'$") { $value = $Matches[1] }   # entre aspas: literal
            else { $value = ($value -replace '(^|\s+)#.*$', '').Trim() }                              # sem aspas: tira "# comentário"
            if ($value) { Set-Item "env:$name" $value } else { Remove-Item "env:$name" -ErrorAction SilentlyContinue }
        }
    }
}

# --- 2. Guarda de somente leitura ---------------------------------------------
if ($File) { $Query = Get-Content $File -Raw -Encoding UTF8 }
if (-not $Query) { throw 'Informe -Query ou -File.' }

# Remove comentários e literais de texto antes de procurar palavras proibidas.
$code = $Query -replace '(?s)/\*.*?\*/', ' ' -replace '--[^\r\n]*', ' ' -replace "'(?:[^']|'')*'", "''"
$code = $code -replace '(?m)^\s*GO\s*$', ';'
$blocked = 'INSERT|UPDATE|DELETE|MERGE|UPSERT|DROP|ALTER|CREATE|TRUNCATE|GRANT|REVOKE|DENY|EXEC|EXECUTE|CALL|COPY|VACUUM|REINDEX|CLUSTER|BACKUP|RESTORE|DBCC|SHUTDOWN|KILL|INTO|LOCK|COMMIT|ROLLBACK|BEGIN|DECLARE|BULK|OPENROWSET|xp_\w+|sp_configure|pg_terminate_backend|pg_cancel_backend|set_config|nextval|setval|lo_\w+|dblink\w*'
if ($code -match "(?i)\b($blocked)\b") {
    throw "Bloqueado: '$($Matches[1])' não é permitido. Este helper só executa leitura (SELECT, WITH, EXPLAIN, SHOW, SET SHOWPLAN_*)."
}
foreach ($stmt in ($code -split ';' | Where-Object { $_.Trim() })) {
    if ($stmt.Trim() -notmatch '(?i)^(SELECT|WITH|EXPLAIN|SHOW|VALUES|TABLE|SET\s+(SHOWPLAN_\w+|STATISTICS\s+\w+)\s+(ON|OFF))\b') {
        throw "Bloqueado: cada comando deve começar com SELECT, WITH, EXPLAIN, SHOW ou SET SHOWPLAN_*. Recebido: '$($stmt.Trim().Split("`n")[0])'"
    }
}
if ($code -match '(?i)\bEXPLAIN\b[^;]*\bANALY[SZ]E\b') {
    Write-Warning 'EXPLAIN ANALYZE executa a consulta de verdade. Use só em consultas baratas.'
}

# --- 3. Execução ----------------------------------------------------------------
$tmp = [IO.Path]::Combine([IO.Path]::GetTempPath(), "dbq_$([guid]::NewGuid().ToString('N')).sql")
# No SQL Server, NOCOUNT tira o "(N linhas afetadas)" da saída (ruído = tokens). Lote próprio por causa do SHOWPLAN.
$body = if ($Engine -eq 'mssql') { "SET NOCOUNT ON;`r`nGO`r`n$Query" } else { $Query }
[IO.File]::WriteAllText($tmp, $body, (New-Object Text.UTF8Encoding $false))
try {
    if ($Engine -eq 'pg') {
        $psql = (Get-Command psql -ErrorAction SilentlyContinue).Source
        if (-not $psql) { $psql = Get-ChildItem 'C:\Program Files\PostgreSQL\*\bin\psql.exe' -ErrorAction SilentlyContinue | Sort-Object FullName -Descending | Select-Object -First 1 -ExpandProperty FullName }
        if (-not $psql) { throw 'psql não encontrado.' }
        if (-not $env:PGPASSWORD -and -not $env:PGPASSFILE) { throw 'PGPASSWORD ausente no .env (veja .env.example).' }
        # Segunda camada: a sessão do Postgres é aberta em modo somente leitura.
        $env:PGOPTIONS = "-c default_transaction_read_only=on -c statement_timeout=$($TimeoutSeconds * 1000)"
        $env:PGCLIENTENCODING = 'UTF8'
        $argv = @('-X', '-q', '--csv', '-v', 'ON_ERROR_STOP=1', '-f', $tmp)
        if ($Database) { $argv += @('-d', $Database) }
        $out = & $psql @argv 2>&1
    }
    else {
        $sqlcmd = (Get-Command sqlcmd -ErrorAction SilentlyContinue).Source
        if (-not $sqlcmd) { throw 'sqlcmd não encontrado.' }
        $server = if ($env:SQLCMDSERVER) { $env:SQLCMDSERVER } else { 'localhost' }
        # SQLCMDUSER/SQLCMDPASSWORD são lidos pelo próprio sqlcmd; sem usuário, usa o login do Windows.
        $argv = @('-S', $server, '-C', '-b', '-W', '-s', '|', '-f', '65001', '-t', $TimeoutSeconds, '-i', $tmp)
        if (-not $env:SQLCMDUSER) { $argv += '-E' }
        if ($Database) { $argv += @('-d', $Database) }
        $out = & $sqlcmd @argv 2>&1
    }
    $code = $LASTEXITCODE
    $lines = @($out | ForEach-Object { "$_" } | Where-Object { $_ -notmatch '^\s*$' })
    if ($lines.Count -gt $MaxRows) {
        $lines[0..($MaxRows - 1)]
        "... [saída cortada: $($lines.Count) linhas; use -MaxRows ou filtre a consulta]"
    }
    else { $lines }
    exit $code
}
finally { Remove-Item $tmp -ErrorAction SilentlyContinue }
