"""(Re)cria as views de um banco no lake/lake.duckdb, o arquivo que o DBeaver e o DuckDB UI abrem.

Um schema por camada (bronze, silver, gold) e, dentro dele, uma view por tabela com o banco no nome
(bronze.chinook_track, gold.db_employees_department_headcount_salary). Cada view aponta para a carga mais recente
NO MOMENTO em que é criada: carga nova só aparece quando o job roda de novo. Na DAG, cada camada chama este job com
--layer e --table (uma instância por tabela) logo depois do seu portão, então a view só muda quando a camada
passou; carga reprovada fica invisível.

Com --table, só a view daquela tabela é refeita. Sem --table, todas as views do banco na camada são refeitas e as de
tabelas que sumiram são apagadas (cada view guarda o banco no comentário); os outros bancos não são tocados.
O arquivo é refeito numa cópia e trocado no fim: se o DBeaver estiver com ele aberto, a troca falha sem estragar
nada (feche a conexão e rode de novo).

Com --view-root, os caminhos gravados nas views são os desse diretório em vez dos do --lake. O Airflow roda no
Linux, mas quem abre as views é o DBeaver no Windows: lá o lake é C:/... (no Linux, um caminho relativo; um link
temporário o faz apontar para o lake de verdade enquanto as views são criadas). Caminho do WSL (/mnt/c/...) vira
C:/... sozinho: o docker-compose passa o lake do host em LAKE_VIEW_ROOT.

Uso:
  python pipelines/lake_views.py --database db_employees                  # as três camadas
  python pipelines/lake_views.py --database db_employees --layer silver
  python pipelines/lake_views.py --database db_employees --layer bronze --table employees.salary
  python pipelines/lake_views.py --database db_employees --view-root "C:/Users/.../data-engineering-agents/lake"
"""

from __future__ import annotations

import argparse
import logging
import os
import posixpath
import re
import shutil
import sys
import tempfile
from pathlib import Path

import duckdb

from bronze_load import ROOT, setup_logging

log = logging.getLogger("lake_views")

LAYERS = ("bronze", "silver", "gold")
FILE = "lake.duckdb"


def windows_root(path: str | None) -> str | None:
    """/mnt/c/Users/x/../lake (o lake visto pelo WSL) -> C:/Users/lake (o mesmo lake visto pelo DBeaver no Windows)."""
    if not path:
        return None
    path = posixpath.normpath(path.replace("\\", "/"))
    m = re.match(r"^/mnt/([a-zA-Z])(/.*)?$", path)
    return f"{m.group(1).upper()}:{m.group(2) or '/'}" if m else path


def build(database: str, lake: Path, layers: tuple[str, ...] = LAYERS, view_root: str | None = None,
          table: str | None = None) -> dict[str, int]:
    lake = lake.resolve()
    root = windows_root(view_root) or lake.as_posix()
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
            folder = lake / layer / database
            tables = sorted(p.name for p in folder.iterdir() if p.is_dir() and any(p.glob("load_date=*"))) if folder.is_dir() else []
            names = [f"{database}_{t.rpartition('.')[2]}" for t in tables]
            if len(set(n.lower() for n in names)) < len(names):
                raise ValueError(f"{layer}/{database}: duas tabelas com o mesmo nome em schemas diferentes da origem")
            if table:   # só a view desta tabela ("schema.tabela" da origem ou o nome da receita do ouro)
                pairs = [(t, n) for t, n in zip(tables, names) if table in (t, t.rpartition(".")[2])]
                if not pairs:
                    raise FileNotFoundError(f"{layer}/{database}: nenhuma carga de {table}")
                con.execute(f'DROP VIEW IF EXISTS "{layer}"."{pairs[0][1]}"')
            else:
                pairs = list(zip(tables, names))
                for (name,) in con.execute("SELECT view_name FROM duckdb_views() WHERE schema_name = ? AND comment = ?",
                                           [layer, database]).fetchall():
                    con.execute(f'DROP VIEW "{layer}"."{name}"')
            for folder_name, name in pairs:
                latest = max(p.name for p in (folder / folder_name).glob("load_date=*"))   # fixa a carga de agora
                file = f"{root}/{layer}/{database}/{folder_name}/{latest}/data.parquet".replace("'", "''")
                con.execute(f'CREATE VIEW "{layer}"."{name}" AS SELECT * FROM read_parquet(\'{file}\')')
                con.execute(f"""COMMENT ON VIEW "{layer}"."{name}" IS '{database.replace("'", "''")}'""")
            tables = [t for t, _ in pairs]
            names = [n for _, n in pairs]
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
    parser.add_argument("--table", help="só a view desta tabela (exige --layer)")
    parser.add_argument("--lake", type=Path, default=ROOT / "lake")
    parser.add_argument("--view-root", default=os.environ.get("LAKE_VIEW_ROOT") or None,
                        help="caminho do lake gravado nas views (padrão: o --lake; env LAKE_VIEW_ROOT)")
    args = parser.parse_args(argv)
    if args.table and not args.layer:
        parser.error("--table exige --layer")
    setup_logging()
    layers = (args.layer,) if args.layer else LAYERS
    log.info("refazendo as views de %s (%s%s) em %s (caminhos: %s)", args.database, ", ".join(layers),
             f", {args.table}" if args.table else "", (args.lake / FILE).as_posix(),
             windows_root(args.view_root) or "os do --lake")
    if not build(args.database, args.lake, layers, args.view_root, args.table):
        log.warning("nenhuma tabela de %s em %s", args.database, ", ".join(layers))
    return 0


if __name__ == "__main__":
    sys.exit(main())
