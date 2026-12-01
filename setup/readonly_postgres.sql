-- Usuário somente leitura do agente no PostgreSQL (14+).
-- Como usar: abra no DBeaver conectado como postgres (qualquer banco), troque a senha abaixo
-- e execute o script inteiro (Alt+X). NÃO salve o arquivo com a senha real.
-- Pode rodar de novo: se o usuário já existir, só ajusta senha e permissões.

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'agent') THEN
        CREATE ROLE agent LOGIN;
    END IF;
END $$;

ALTER ROLE agent WITH LOGIN PASSWORD 'TROQUE_A_SENHA';

-- Leitura de todas as tabelas, views e sequences, em todos os bancos (atuais e futuros).
GRANT pg_read_all_data TO agent;

-- Estatísticas completas de todas as sessões (db-monitor-queries).
GRANT pg_read_all_stats TO agent;

-- Proteção aplicada pelo próprio servidor em toda sessão deste usuário.
ALTER ROLE agent SET default_transaction_read_only = on;
ALTER ROLE agent SET statement_timeout = '30s';

-- Opcional, top queries no db-monitor-queries: exige shared_preload_libraries = 'pg_stat_statements'
-- no postgresql.conf e reinício do serviço. Depois, em cada banco que quiser monitorar:
-- CREATE EXTENSION IF NOT EXISTS pg_stat_statements;

-- Para remover o usuário (se der erro de dependência, rode antes DROP OWNED BY agent; no banco citado):
-- DROP ROLE agent;
