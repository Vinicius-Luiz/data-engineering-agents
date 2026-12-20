"""(Re)cria as views de um banco no lake/gold.duckdb, o arquivo que o DBeaver e o DuckDB UI abrem.

Um schema por camada (<banco>_bronze, <banco>_silver, <banco>_gold) e uma view por tabela, sempre na carga
mais recente (load_date máximo): carga nova aparece sozinha; rodar de novo só importa quando entra tabela nova.
Os schemas dos outros bancos não são tocados. O arquivo é refeito numa cópia e trocado no fim: se o DBeaver
estiver com ele aberto, a troca falha sem estragar nada (feche a conexão e rode de novo).

Com --view-root, os caminhos gravados nas views são os desse diretório em vez dos do --lake. O Airflow roda no
Linux, mas quem abre as views é o DBeaver no Windows: lá o lake é C:/... (no Linux, um caminho relativo; um link
temporário o faz apontar para o lake de verdade enquanto as views são criadas).

Uso:
  python pipelines/lake_views.py --database db_employees
  python pipelines/lake_views.py --database db_employees --view-root "C:/Users/.../data-engineering-agents/lake"
"""

from __future__ import annotations

import argparse
import logging
import os
import shutil
import sys
import tempfile
from pathlib import Path

import duckdb

from bronze_load import ROOT, setup_logging

log = logging.getLogger("lake_views")

LAYERS = ("bronze", "silver", "gold")


def build(database: str, lake: Path, view_root: str | None = None) -> dict[str, int]:
    lake = lake.resolve()
    root = view_root or lake.as_posix()
    target = lake / "gold.duckdb"
    staging = target.with_name("gold.duckdb.tmp")
    if staging.exists():
        staging.unlink()
    if target.exists():
        shutil.copyfile(target, staging)
    cwd = os.getcwd()
    if root != lake.as_posix():
        link = Path(tempfile.mkdtemp(), root)
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(lake)
        os.chdir(link.parents[len(Path(root).parts) - 1])
    counts = {}
    try:
        con = duckdb.connect(str(staging))
        for layer in LAYERS:
            schema = f"{database}_{layer}"
            con.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')
            folder = lake / layer / database
            tables = sorted(p.name for p in folder.iterdir() if p.is_dir() and any(p.glob("load_date=*"))) if folder.is_dir() else []
            if not tables:
                continue
            con.execute(f'CREATE SCHEMA "{schema}"')
            for table in tables:
                files = f"{root}/{layer}/{database}/{table}/load_date=*/data.parquet".replace("'", "''")
                scan = f"read_parquet('{files}', hive_partitioning = true)"
                con.execute(f'CREATE VIEW "{schema}"."{table.rpartition(".")[2]}" AS SELECT * EXCLUDE (load_date) '
                            f"FROM {scan} WHERE load_date = (SELECT MAX(load_date) FROM {scan})")
            counts[schema] = len(tables)
            log.info("%s: %d views (%s)", schema, len(tables), ", ".join(tables))
        con.execute("CHECKPOINT")
        con.close()
        try:
            os.replace(staging, target)
        except PermissionError:
            log.error("%s está aberto em outro programa (DBeaver?). Feche a conexão e rode de novo", target)
            raise
    finally:
        os.chdir(cwd)
        if staging.exists():
            staging.unlink()
    return counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="(Re)cria as views de um banco no lake/gold.duckdb.")
    parser.add_argument("--database", required=True, help="pasta do banco no lake (ex.: db_employees)")
    parser.add_argument("--lake", type=Path, default=ROOT / "lake")
    parser.add_argument("--view-root", default=os.environ.get("LAKE_VIEW_ROOT") or None,
                        help="caminho do lake gravado nas views (padrão: o --lake; env LAKE_VIEW_ROOT)")
    args = parser.parse_args(argv)
    setup_logging()
    log.info("refazendo as views de %s em %s (caminhos: %s)", args.database, (args.lake / "gold.duckdb").as_posix(), args.view_root or "os do --lake")
    if not build(args.database, args.lake, args.view_root):
        log.warning("nenhuma camada de %s encontrada no lake", args.database)
    return 0


if __name__ == "__main__":
    sys.exit(main())
