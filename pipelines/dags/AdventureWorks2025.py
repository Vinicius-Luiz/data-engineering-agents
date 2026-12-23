"""DAG do lake do AdventureWorks2025: cada camada grava, passa no portão e só então ganha as views no lake/lake.duckdb.

bronze [ ] → portao_bronze → views_bronze [ ] → prata [ ] → portao_prata → views_prata [ ]
           → ouro [ ] → portao_ouro → views_ouro [ ]

Cada camada e as suas views são tasks mapeadas (.expand, o [ ] acima), uma instância por tabela do contrato
(bronze e prata) ou por receita (ouro); a lista sai do contrato e de pipelines/gold/, então tabela nova vira task
nova sem mexer aqui. As views gravam todas o mesmo lake/lake.duckdb, por isso rodam uma de cada vez.
As tasks só chamam os jobs de pipelines/: nenhuma lógica de ETL mora na DAG.

Portão: pipelines/contract_gate.py roda o SQL do contrato na camada recém-gravada. Falha de severidade error
para a DAG (sem retry); warning e problema conhecido (id citado no limitations do contrato) só aparecem no log.

Sem deferrable/reschedule: esses modos liberam o worker enquanto uma task ESPERA algo externo (sensor, job
remoto). Aqui toda task é Python trabalhando, do início ao fim, e não há nada a esperar.

Formato conferido pelo dag-review (.claude/skills/dag-review/SKILL.md); referência: db_employees.py.
"""

from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

from airflow.sdk.exceptions import AirflowFailException
from airflow.sdk import dag, get_current_context, task

DATABASE = "AdventureWorks2025"
PIPELINES = Path(__file__).resolve().parents[1]
ROOT = PIPELINES.parent
CONTRACT = ROOT / "contracts" / DATABASE / "contract.odcs.yaml"
CONTRACT_GOLD = ROOT / "contracts" / DATABASE / "gold"   # um contrato por tabela do ouro
sys.path.insert(0, str(PIPELINES))


def run(job, argv: list[str]) -> None:
    """Roda o main() de um job de pipelines/ e transforma o código de saída em sucesso ou falha da task."""
    code = job(argv)
    if code == 1:
        raise AirflowFailException(f"{job.__module__}: bloqueado (código 1)")   # portão: não adianta repetir
    if code:
        raise RuntimeError(f"{job.__module__}: saiu com código {code}")


def load_date() -> str:
    """Partição da execução: a data local (env TZ) em que a run foi pedida. Repetir a run regrava a mesma partição."""
    return get_current_context()["dag_run"].run_after.astimezone().date().isoformat()


def label(name: str) -> None:
    get_current_context()["tabela"] = name   # nome da instância mapeada na UI (map_index_template)


@dag(
    dag_id=f"lake_{DATABASE}",
    schedule="@daily",
    start_date=dt.datetime(2026, 12, 1),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": dt.timedelta(minutes=2), "execution_timeout": dt.timedelta(minutes=30)},
    tags=["lake", DATABASE],
    doc_md=__doc__,
)
def lake_AdventureWorks2025():
    @task
    def tabelas() -> list[str]:
        import yaml
        from bronze_load import tables
        return list(tables(yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))))

    @task
    def receitas() -> list[str]:
        return sorted(p.stem for p in (PIPELINES / "gold" / DATABASE).glob("*.sql"))

    @task(map_index_template="{{ tabela }}", max_active_tis_per_dag=2)   # 2 por vez: poupa o banco de origem
    def bronze(tabela: str) -> None:
        import bronze_load
        label(tabela)
        run(bronze_load.main, ["--contract", str(CONTRACT), "--table", tabela, "--load-date", load_date()])

    @task(map_index_template="{{ tabela }}")
    def prata(tabela: str) -> None:
        import silver_transform
        label(tabela)
        run(silver_transform.main, ["--contract", str(CONTRACT), "--table", tabela])

    @task(map_index_template="{{ tabela }}")
    def ouro(tabela: str) -> None:
        import gold_build
        label(tabela)
        run(gold_build.main, ["--database", DATABASE, "--table", tabela, "--load-date", load_date()])

    @task(retries=0)
    def portao(contrato: str, camada: str) -> None:
        import contract_gate
        run(contract_gate.main, ["--contract", contrato, "--layer", camada, "--database", DATABASE])

    @task(map_index_template="{{ tabela }}", max_active_tis_per_dag=1)   # 1 por vez: todas gravam o lake.duckdb
    def views(camada: str, tabela: str) -> None:
        import lake_views
        label(tabela)
        run(lake_views.main, ["--database", DATABASE, "--layer", camada, "--table", tabela])   # caminho do Windows: env LAKE_VIEW_ROOT

    lista, lista_ouro = tabelas(), receitas()
    # Cada camada: grava → portão → views da camada → próxima camada. DBeaver segurando o lake.duckdb faz a
    # views falhar e a próxima camada esperar: feche a conexão e limpe a task.
    (
        bronze.expand(tabela=lista)
        >> portao.override(task_id="portao_bronze")(str(CONTRACT), "bronze")
        >> views.override(task_id="views_bronze").partial(camada="bronze").expand(tabela=lista)
        >> prata.expand(tabela=lista)
        >> portao.override(task_id="portao_prata")(str(CONTRACT), "silver")
        >> views.override(task_id="views_prata").partial(camada="silver").expand(tabela=lista)
        >> ouro.expand(tabela=lista_ouro)
        >> portao.override(task_id="portao_ouro")(str(CONTRACT_GOLD), "gold")
        >> views.override(task_id="views_ouro").partial(camada="gold").expand(tabela=lista_ouro)
    )


lake_AdventureWorks2025()
