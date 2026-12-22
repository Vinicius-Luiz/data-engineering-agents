# Data Engineering Agents

Agentes de IA para o dia a dia de engenharia de dados. Cada agente é um conjunto de **instruções em Markdown** (as *skills*), e quem as executa é a ferramenta de IA que você já usa: Claude Code, Codex, Cursor. Ela lê as instruções, consulta os bancos **só para leitura** e devolve um relatório. Não há chave de API nem código de agente para manter.

## Os três agentes

| Agente | Pergunta que responde | Um exemplo real |
|---|---|---|
| **SQL Reviewer** | "Esta **query** está certa?" | Achou o join que multiplicava a receita por gênero por 2,46 |
| **Contratos de dados** ([ODCS](https://bitol-io.github.io/open-data-contract-standard/latest/)) | "Este **dado** cumpre o que promete?" | Achou 100.645 posts com autor inexistente e uma mudança de schema que quebraria 5 relatórios |
| **Analista** | "O que os **dados** dizem?" | Respondeu "quantos funcionários temos hoje?" com 240.124, e não com os 300.027 de um `COUNT(*)`, porque o contrato define o que é "hoje" |

Os três se apoiam no **contrato**, o documento que diz o que cada tabela e coluna significa. Quando o contrato diz que `amount` é o salário anual e não o valor pago, um `SUM(amount)` suspeito vira um erro claro.

## Como tudo se encaixa

```
  banco de origem ──► bronze ──► prata ──► ouro          (o data lake local, em pipelines/)
   (PostgreSQL,       cópia      limpa     as queries
    SQL Server)       fiel       pelo      de negócio
                                 padrão    do time
        │               │          │         │
        └───────────────┴────┬─────┴─────────┘
                             │
          contratos ODCS: o que cada camada promete       (contracts/)
                             │
     ┌───────────────────────┼────────────────────────┐
  SQL Reviewer          Contratos                  Analista
  revisa as queries     confere cada camada,       responde perguntas,
  do ouro               explica as falhas          pelo ouro quando ele está aprovado
     └───────────────────────┼────────────────────────┘
                             ▼
            respostas na conversa (em reports/ só se você pedir)
```

## Começo rápido

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env        # preencha as credenciais: veja setup/README.md
```

Abra a pasta na sua ferramenta de IA e peça em português mesmo. Ela escolhe as skills sozinha, pelo [ROUTE.md](ROUTE.md).

- "Revise as queries em `pipelines/gold/pagila`"
- "Por que esta query está lenta?"
- "Gere o contrato do banco northwind"
- "O db_employees cumpre o contrato?"
- "Mudei o contrato do db_employees. Isso quebra alguém?"
- "O check falhou: por quê, desde quando e quem é afetado?"
- "A prata do chinook cumpre o contrato?"
- "Quantos funcionários o db_employees tem hoje?"

## Onde fica cada coisa

A pergunta que mais importa é: **posso apagar?**

| Pasta | O que tem | Pode apagar? |
|---|---|---|
| [`contracts/<banco>/`](contracts/) | Os contratos: `contract.odcs.yaml` (origem, bronze e prata) e `gold/<tabela>.odcs.yaml` (ouro, um por tabela) | **Não.** O humano assina |
| [`contracts/INDEX.md`](contracts/INDEX.md) | Índice dos contratos, uma linha por tabela: onde o agente (e você) começa a procurar | Sim. `tools/contract_index.py` recria |
| [`pipelines/gold/<banco>/`](pipelines/gold/) | As queries de negócio do time, como foram escritas, certas ou não | **Não.** Correção só com aprovação humana |
| `reports/<banco>/` | Relatórios salvos dos agentes. Só existe quando você pede ("salve o relatório") | **Sim.** Rodar o agente de novo reescreve |
| `lake/` | Os dados das camadas, em Parquet | Sim. Fica fora do git; os jobs recriam |

O resto do projeto:

```
.claude/skills/    as skills, uma pasta por skill
ROUTE.md           pedido → sequência de skills
AGENTS.md          as regras do projeto, lidas pela IA em toda sessão (CLAUDE.md aponta para ele)
tools/             o pouco que é código: regras SQL, compilador de contratos, consulta só leitura
pipelines/         os jobs do lake (bronze_load.py, silver_transform.py, gold_build.py), o portão e as DAGs do Airflow
docs/              arquitetura, padrão do lake, como criar skills e histórias de uso real
evals/             casos de teste de cada skill e o histórico de resultados
tests/             testes do código (pytest)
setup/             credenciais e o usuário só leitura
```

## O data lake local

O lake simula uma plataforma de dados, para os agentes trabalharem sobre algo parecido com produção. Três jobs carregam as camadas, **uma tabela por execução**:

| Camada | Job | O que faz |
|---|---|---|
| **bronze** | [`bronze_load.py`](pipelines/bronze_load.py) | Copia da origem as tabelas e colunas que o contrato promete, sem mudar nada |
| **prata** | [`silver_transform.py`](pipelines/silver_transform.py) | Limpa a bronze pelo [padrão do lake](docs/padrao-lake.md), as mesmas regras em toda tabela |
| **ouro** | [`gold_build.py`](pipelines/gold_build.py) | Roda cada query de `pipelines/gold/<banco>/` sobre a prata. Se a query tiver um erro grave, como um produto cartesiano, a task falha |

Com o Airflow, a DAG [`lake_db_employees`](pipelines/dags/db_employees.py) roda as três camadas, uma task por tabela, e confere cada camada contra o contrato antes da próxima ([`contract_gate.py`](pipelines/contract_gate.py)). Regra `error` que falha para a DAG; problema conhecido (citado no `limitations` do contrato) só avisa. Cada camada que passa no portão ganha na hora as suas views no `lake/lake.duckdb` (schemas `bronze`, `silver` e `gold`; views `<banco>_<tabela>`), e carga reprovada não aparece nelas. Para subir, no WSL:

```bash
cd pipelines/airflow && LAKE_VIEW_ROOT=$(wslpath -m ../../lake) docker compose up -d --build
```

A UI fica em http://localhost:8080. Sem o Airflow, para carregar um banco inteiro:

```powershell
$c = "contracts/db_employees/contract.odcs.yaml"
foreach ($t in .\.venv\Scripts\python pipelines/bronze_load.py --contract $c --list) { .\.venv\Scripts\python pipelines/bronze_load.py --contract $c --table $t }
foreach ($t in .\.venv\Scripts\python pipelines/silver_transform.py --contract $c --list) { .\.venv\Scripts\python pipelines/silver_transform.py --contract $c --table $t }
foreach ($t in .\.venv\Scripts\python pipelines/gold_build.py --database db_employees --list) { .\.venv\Scripts\python pipelines/gold_build.py --database db_employees --table $t }
.\.venv\Scripts\python pipelines/lake_views.py --database db_employees   # views das três camadas no lake/lake.duckdb
```

Depois, pergunte "a prata do chinook cumpre o contrato?" ou "o ouro bate com a prata?". O agente de contratos confere cada camada e diz onde cada falha nasceu: na origem, na carga, na limpeza ou na query. Hoje os cinco ouros **não cumprem** o contrato, de propósito: as queries do time têm defeitos, e o contrato do ouro os denuncia. Peça "revise as queries do ouro do chinook" e o SQL Reviewer diz qual é o defeito e como corrigir.

## Segurança

- **Só leitura.** Toda consulta passa por `tools/db.ps1`, que recusa escrita, e o usuário do banco não tem permissão de escrever.
- **As senhas ficam no `.env`**, fora do git. A IA nunca o lê.
- **A IA não altera nada no banco.** Uma correção vira um script para você revisar e executar.

## Leia mais

- [Primeira história](docs/storys/historia-db_employees.md): **comece por aqui.** Os agentes descobrindo, num banco real, por que um painel contava 22 mil funcionários a mais.
- [Segunda história](docs/storys/historia-db_employees-2.md): a triagem das falhas e o analista respondendo pelo contrato.
- [História do lake](docs/storys/historia-chinook-lake.md): uma receita com defeito atravessando bronze, prata e ouro.
- [História do Airflow](docs/storys/historia-pagila-airflow.md): a DAG diária barrando o ouro e flagrando um ranking que mudava de ator sozinho.
- [Arquitetura](docs/arquitetura.md): por que é assim. Skills em vez de código, o que é Python, como o lake e os contratos foram pensados.
- [Como ler um contrato ODCS](docs/ODCS.md): cada parâmetro dos contratos, e a diferença entre o da origem e o do ouro.
- [Padrão do lake](docs/padrao-lake.md): as regras de limpeza da prata.
- [Criando skills](docs/criando-skills.md): como criar um agente novo.

## Para quem desenvolve

```powershell
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\check-jsonschema --schemafile tools/odcs-json-schema-v3.2.0.json contracts/*/*.odcs.yaml contracts/*/gold/*.odcs.yaml
```

Mudou uma skill? Peça à IA "use a skill eval-skills em <skill>" antes e depois da mudança, na mesma conversa, e compare. Os evals (`evals/<skill>/casos.md` + `gabarito.yaml`) não usam banco: os casos são de uma loja fictícia.

## Em aberto

- [ ] Preencher dono e SLA dos contratos e promover os primeiros para `active`
- [ ] Airflow orquestrando as cargas, com o check de contrato entre as camadas
- [ ] Revisão automática em PRs, com a ferramenta de IA em modo headless
- [ ] Open source ou uso interno? Divisão dos próximos agentes com o Aron
