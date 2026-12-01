-- Login somente leitura do agente no SQL Server.
-- Como usar: abra no DBeaver (ou SSMS) conectado como administrador, banco master, troque a senha abaixo
-- e execute o script inteiro (Alt+X). NÃO salve o arquivo com a senha real.
-- Pode rodar de novo: se o login já existir, mantém a senha e só completa as permissões.

-- 1. Login no servidor.
IF SUSER_ID(N'agent') IS NULL
    CREATE LOGIN agent WITH PASSWORD = N'TROQUE_A_SENHA', CHECK_POLICY = ON, DEFAULT_DATABASE = master;

-- 2. Permissões de servidor: só leitura, valem para todos os bancos (atuais e futuros).
GRANT CONNECT ANY DATABASE TO agent;        -- entra em qualquer banco
GRANT SELECT ALL USER SECURABLES TO agent;  -- lê tabelas e views
GRANT VIEW ANY DEFINITION TO agent;         -- catálogo, definições de views e colunas calculadas
GRANT VIEW SERVER STATE TO agent;           -- DMVs e Query Store (db-monitor-queries)

-- 3. Plano de execução (sql-explain-plan): a permissão SHOWPLAN só existe por banco.
--    Cria o usuário e concede SHOWPLAN em cada banco de usuário. Rode de novo quando criar bancos novos.
EXEC sys.sp_MSforeachdb N'
IF DB_ID(''?'') > 4
   AND DATABASEPROPERTYEX(''?'', ''Status'') = ''ONLINE''
   AND DATABASEPROPERTYEX(''?'', ''Updateability'') = ''READ_WRITE''
BEGIN
    USE [?];
    IF USER_ID(N''agent'') IS NULL CREATE USER agent FOR LOGIN agent;
    GRANT SHOWPLAN TO agent;
END';

-- Para trocar a senha de um login que já existe:
-- ALTER LOGIN agent WITH PASSWORD = N'NOVA_SENHA';

-- Para remover o login:
-- DROP LOGIN agent;
