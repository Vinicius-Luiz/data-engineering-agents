# Setup: credenciais dos bancos

O agente lê as credenciais do `.env` por meio de `tools/db.ps1`. O LLM nunca vê a senha.

## 1. Crie o usuário `agent` somente leitura em cada banco

Os scripts são SQL puro. Para rodar:

1. Abra o script no DBeaver (ou SSMS), conectado como administrador.
2. Troque `TROQUE_A_SENHA` pela senha.
3. Execute o script inteiro (**Alt+X**).
4. Feche **sem salvar**, para a senha não ir para o git.

| Script | Conecte como | O que o `agent` recebe |
|---|---|---|
| [readonly_postgres.sql](readonly_postgres.sql) | `postgres`, em qualquer banco | `pg_read_all_data`, `pg_read_all_stats`, sessão sempre read-only, timeout de 30 s |
| [readonly_sqlserver.sql](readonly_sqlserver.sql) | administrador, banco `master` | Leitura em todos os bancos, catálogo (`VIEW ANY DEFINITION`), DMVs/Query Store (`VIEW SERVER STATE`), plano estimado (`SHOWPLAN`) |

**Já tem o `agent`?** Pode rodar mesmo assim. O script só completa as permissões que faltam:

- **SQL Server:** a senha atual é mantida. Para trocar, use o `ALTER LOGIN` comentado no fim do script.
- **PostgreSQL:** a senha é redefinida para a que estiver no script.

**Bancos criados depois:** no SQL Server, rode o script de novo para conceder `SHOWPLAN` neles. No PostgreSQL não precisa.

**Para remover o usuário:** os comandos estão comentados no fim de cada script.

## 2. Preencha o `.env`

```powershell
Copy-Item .env.example .env   # se ainda não existir
```

```ini
PGHOST=localhost
PGPORT=5432
PGDATABASE=postgres
PGUSER=agent
PGPASSWORD=<a senha que você definiu>

SQLCMDSERVER=localhost
SQLCMDDBNAME=master
SQLCMDUSER=agent                 # deixe vazio para usar o seu login do Windows
SQLCMDPASSWORD=<a senha que você definiu>
```

São os nomes que o `psql` e o `sqlcmd` já entendem nativamente. Não existe código de configuração no projeto.

## 3. Teste

Peça à IA: "use a skill db-connect nos dois bancos". Ela confere a conexão **e** as permissões, e diz qual skill fica limitada se faltar alguma.

Ou, direto no terminal:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools/db.ps1 -Engine pg -Query "SELECT current_user"
powershell -NoProfile -ExecutionPolicy Bypass -File tools/db.ps1 -Engine mssql -Query "SELECT SUSER_NAME()"
```

## MCP no lugar da CLI?

Também funciona: servidores MCP para PostgreSQL e SQL Server dão ao LLM ferramentas de consulta em vez de comandos de terminal. Neste projeto ficamos com a CLI porque:

- o `psql` e o `sqlcmd` já estão instalados;
- funcionam em qualquer ferramenta de IA com terminal;
- não exigem um processo a mais rodando;
- a proteção de leitura fica num script que você consegue ler.

Considere MCP quando usar uma IA **sem** terminal, ou quando quiser permissões por ferramenta. Nesse caso, configure o servidor MCP com o mesmo usuário `agent`.
