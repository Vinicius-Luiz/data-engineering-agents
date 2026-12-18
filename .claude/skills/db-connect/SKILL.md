---
name: db-connect
description: Verifica o acesso read-only ao PostgreSQL ou SQL Server local e lista os bancos disponíveis. Use antes de qualquer skill db-* ou quando o usuário perguntar quais bancos existem.
---

# db-connect

Confirma que o agente alcança o banco, com qual usuário e que privilégios ele tem. Não lê dados.

## Como consultar

Sempre via `tools/db.ps1`, que carrega o `.env` e recusa escrita:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools/db.ps1 -Engine <pg|mssql> [-Database <nome>] -Query "<SELECT ...>"
```

Para consultas longas, grave num arquivo temporário e use `-File`. Saída: PostgreSQL em CSV, SQL Server separado por `|`.

## Passos

1. **Teste a conexão e o usuário.**
   - PostgreSQL:
     ```sql
     SELECT current_user, version(), current_setting('default_transaction_read_only') AS read_only,
            rolsuper AS is_superuser
       FROM pg_roles WHERE rolname = current_user;
     ```
   - SQL Server:
     ```sql
     SELECT SUSER_NAME() AS login, SERVERPROPERTY('ProductVersion') AS version, SERVERPROPERTY('Edition') AS edition,
            IS_SRVROLEMEMBER('sysadmin') AS is_sysadmin;
     ```
2. **Liste os bancos** (ignore os de sistema).
   - PostgreSQL: `SELECT datname FROM pg_database WHERE NOT datistemplate ORDER BY 1;`
   - SQL Server: `SELECT name, compatibility_level, is_query_store_on FROM sys.databases WHERE database_id > 4 ORDER BY name;`
3. **Avalie o risco do usuário.** Se `is_superuser = true` (PostgreSQL) ou `is_sysadmin = 1` (SQL Server), avise uma vez: o `tools/db.ps1` bloqueia escrita, mas o ideal é um usuário read-only (`setup/README.md`). Continue normalmente.
4. **Confira as permissões que as outras skills usam.** Sem elas, as consultas **não dão erro: voltam vazias ou com `NULL`**, e você concluiria errado.
   - PostgreSQL:
     ```sql
     SELECT pg_has_role(current_user, 'pg_read_all_data', 'MEMBER')  AS read_all_data,
            pg_has_role(current_user, 'pg_read_all_stats', 'MEMBER') AS read_all_stats,
            EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'pg_stat_statements') AS pg_stat_statements;
     ```
   - SQL Server (rode no banco-alvo, com `-Database`):
     ```sql
     SELECT HAS_PERMS_BY_NAME(NULL, NULL, 'VIEW ANY DEFINITION') AS view_definition,
            HAS_PERMS_BY_NAME(NULL, NULL, 'VIEW SERVER STATE')   AS view_server_state,
            HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'SHOWPLAN') AS showplan;
     ```

   | Faltando | O que deixa de funcionar |
   |---|---|
   | `view_definition` (SQL Server) | Definição de views e colunas calculadas volta `NULL` (`db-explore-schema`, passo 5) |
   | `view_server_state` (SQL Server) / `read_all_stats` (PostgreSQL) | Query Store, DMVs e estatísticas de outras sessões (`db-monitor-queries`) |
   | `showplan` (SQL Server) | Plano estimado (`sql-explain-plan`) |
   | `pg_stat_statements` (PostgreSQL) | Top queries do `db-monitor-queries` (as outras visões continuam) |

   Para conceder, aponte `setup/readonly_sqlserver.sql` ou `setup/readonly_postgres.sql` (o humano executa). Siga com o que for possível e diga o que ficou de fora.

## Erros comuns

| Mensagem | Causa | O que dizer ao usuário |
|---|---|---|
| `PGPASSWORD ausente no .env` | `.env` sem credenciais do PostgreSQL | Preencher conforme `setup/README.md` |
| `password authentication failed` | Usuário ou senha errados | Conferir `PGUSER`/`PGPASSWORD` no `.env` |
| `Login failed for user` | Login SQL errado, ou servidor só aceita Windows | Deixar `SQLCMDUSER` vazio para usar o login do Windows |
| `certificate` / `SSL` | Certificado autoassinado | O helper já usa `-C`; verifique se `SQLCMDSERVER` aponta para a máquina local |
| `não encontrado` (`psql`/`sqlcmd`) | Cliente não instalado ou fora do PATH | Instalar o cliente do banco |

Nunca peça a senha no chat e nunca leia o `.env` para "conferir".

## Saída

Um resumo curto, que as próximas skills usam:

```
Banco: SQL Server 2025 (localhost) · login: agent · sysadmin: não
Permissões: view_definition ✗ · view_server_state ✗ · showplan ✗ → sem planos, monitoramento nem definições de views
Bancos: AdventureWorks2025 (QS on), StackOverflow2010 (compat 100, QS off), WideWorldImporters (QS on)
```
