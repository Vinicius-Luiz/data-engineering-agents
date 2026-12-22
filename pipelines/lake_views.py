"""(Re)cria as views de um banco no lake/lake.duckdb, o arquivo que o DBeaver e o DuckDB UI abrem.

Um schema por camada (bronze, silver, gold) e, dentro dele, uma view por tabela com o banco no nome
(bronze.chinook_track, gold.db_employees_department_headcount_salary). Cada view aponta para a carga mais recente
NO MOMENTO em que é criada: carga nova só aparece quando o job roda de novo. Na DAG, cada camada chama este job com
--layer logo depois do seu portão, então a view só muda quando a camada passou; carga reprovada fica invisível.

Só as views do banco pedido são refeitas (cada view guarda o banco no comentário); os outros bancos não são tocados.
O arquivo é refeito numa cópia e trocado no fim: se o DBeaver estiver com ele aberto, a troca falha sem estragar
nada (feche a conexão e rode de novo).

Com --view-root, os caminhos gravados nas views são os desse diretório em vez dos do --lake. O Airflow roda no
Linux, mas quem abre as views é o DBeaver no Windows: lá o lake é C:/... (no Linux, um caminho relativo; um link
temporário o faz apontar para o lake de verdade enquanto as views são criadas).

Uso:
  python pipelines/lake_views.py --database db_employees                  # as três camadas
  python pipelines/lake_views.py --database db_employees --layer silver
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
FILE = "lake.duckdb"


def build(database: str, lake: Path, layers: tuple[str, ...] = LAYERS, view_root: str | None = None) -> dict[str, int]:
    lake = lake.resolve()
    root = view_root or lake.as_posix()
    target = lake / FILE
    staging = target.with_name(FILE + ".tmp")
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
        for layer in layers:
            con.execute(f'CREATE SCHEMA IF NOT EXISTS "{layer}"')
            for (name,) in con.execute("SELECT view_name FROM duckdb_views() WHERE schema_name = ? AND comment = ?",
                                       [layer, database]).fetchall():
                con.execute(f'DROP VIEW "{layer}"."{name}"')
            folder = lake / layer / database
            tables = sorted(p.name for p in folder.iterdir() if p.is_dir() and any(p.glob("load_date=*"))) if folder.is_dir() else []
            names = [f"{database}_{t.rpartition('.')[2]}" for t in tables]
            if len(set(n.lower() for n in names)) < len(names):
                raise ValueError(f"{layer}/{database}: duas tabelas com o mesmo nome em schemas diferentes da origem")
            for table, name in zip(tables, names):
                latest = max(p.name for p in (folder / table).glob("load_date=*"))   # fixa a carga de agora
                file = f"{root}/{layer}/{database}/{table}/{latest}/data.parquet".replace("'", "''")
                con.execute(f'CREATE VIEW "{layer}"."{name}" AS SELECT * FROM read_parquet(\'{file}\')')
                con.execute(f"""COMMENT ON VIEW "{layer}"."{name}" IS '{database.replace("'", "''")}'""")
            if tables:
                counts[layer] = len(tables)
                log.info("%s: %d views de %s (%s)", layer, len(tables), database, ", ".join(names))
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
    parser = argparse.ArgumentParser(description=f"(Re)cria as views de um banco no lake/{FILE}.")
    parser.add_argument("--database", required=True, help="pasta do banco no lake (ex.: db_employees)")
    parser.add_argument("--layer", choices=LAYERS, help="só esta camada (padrão: as três)")
    parser.add_argument("--lake", type=Path, default=ROOT / "lake")
    parser.add_argument("--view-root", default=os.environ.get("LAKE_VIEW_ROOT") or None,
                        help="caminho do lake gravado nas views (padrão: o --lake; env LAKE_VIEW_ROOT)")
    args = parser.parse_args(argv)
    setup_logging()
    layers = (args.layer,) if args.layer else LAYERS
    log.info("refazendo as views de %s (%s) em %s (caminhos: %s)", args.database, ", ".join(layers),
             (args.lake / FILE).as_posix(), args.view_root or "os do --lake")
    if not build(args.database, args.lake, layers, args.view_root):
        log.warning("nenhuma tabela de %s em %s", args.database, ", ".join(layers))
    return 0


if __name__ == "__main__":
    sys.exit(main())
