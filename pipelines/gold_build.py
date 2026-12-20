"""Camada ouro: materializa UMA tabela de negócio a partir da prata, rodando um .sql no DuckDB.

Uma execução = uma tabela (futura task do Airflow, depois das tasks prata de que ela depende).
A receita é pipelines/gold/<banco>/<tabela>.sql: um único SELECT escrito com os nomes da origem
(employees.salary, dbo.Posts...), que aqui apontam para a carga mais recente da prata. Nomes sem schema
(como no PostgreSQL, que usa o search_path) também resolvem: os schemas da prata entram no search_path.

Portão de qualidade: antes de rodar, a receita passa pelo tools/sql_rules.py (dialeto duckdb). Achado de
severidade error (ex.: SR002, produto cartesiano) faz a task falhar sem gravar nada: a receita precisa ser
corrigida por um humano, depois da revisão do sql-review.

  lake/gold/<banco>/gold.<tabela>/load_date=AAAA-MM-DD/data.parquet
  lake/gold/<banco>/gold.<tabela>/load_date=AAAA-MM-DD/_load.json   (linhas, colunas, receita, prata usada)

Uso:
  python pipelines/gold_build.py --database db_employees --list
  python pipelines/gold_build.py --database db_employees --table department_headcount [--load-date 2026-12-18]
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import shutil
import sys
from pathlib import Path

import duckdb

from bronze_load import ROOT, publish, setup_logging

sys.path.insert(0, str(ROOT / "tools"))
import sql_rules  # noqa: E402

RECIPES = ROOT / "pipelines" / "gold"
log = logging.getLogger("gold_build")


class RecipeError(Exception):
    """A receita não é um único SELECT, não existe ou foi barrada pelo portão de qualidade."""


def silver_views(con: duckdb.DuckDBPyConnection, silver: Path) -> dict[str, str]:
    """Uma view por tabela da prata, com o nome da origem, na carga mais recente. Devolve tabela -> partição."""
    used = {}
    for table_dir in sorted(p for p in silver.iterdir() if p.is_dir()):
        parts = sorted(p for p in table_dir.glob("load_date=*") if p.is_dir() and not p.name.endswith(".tmp"))
        if not parts:
            continue
        schema, _, table = table_dir.name.rpartition(".")
        path = (parts[-1] / "data.parquet").as_posix().replace("'", "''")
        con.execute(f'CREATE SCHEMA IF NOT EXISTS "{schema}"')
        con.execute(f'CREATE VIEW "{schema}"."{table}" AS SELECT * FROM read_parquet(\'{path}\', hive_partitioning = false)')
        used[table_dir.name] = parts[-1].name
    schemas = sorted({t.rpartition(".")[0] for t in used})
    if schemas:
        con.execute(f"SET search_path = '{','.join(schemas)}'")
    return used


def recipe(database: str, table: str) -> str:
    path = RECIPES / database / f"{table}.sql"
    if not path.exists():
        raise RecipeError(f"receita {path.relative_to(ROOT).as_posix()} não existe; use --list")
    sql = path.read_text(encoding="utf-8")
    statements = duckdb.extract_statements(sql)
    if len(statements) != 1 or statements[0].type != duckdb.StatementType.SELECT:
        raise RecipeError(f"{path.name}: a receita precisa ser um único SELECT")
    findings, _ = sql_rules.check(sql, path.name, "duckdb")
    errors = [f for f in findings if f.severity == "error"]
    for f in findings:
        if f.severity != "error":
            log.warning("%s: linha %s %s %s (não bloqueia)", path.name, f.line, f.rule, f.message)
    if errors:
        raise RecipeError(f"{path.name}: barrada pelo portão de qualidade: "
                          + "; ".join(f"linha {f.line} {f.rule} {f.message}" for f in errors))
    lines = sql.rstrip().splitlines()
    while lines and (not lines[-1].strip() or lines[-1].lstrip().startswith("--")):
        lines.pop()                                  # comentários depois do SELECT (ex.: a nota de dialeto)
    return "\n".join(lines).rstrip().rstrip(";")


def parquet_safe(con: duckdb.DuckDBPyConnection, sql: str) -> str:
    """SUM de inteiros dá HUGEINT, que o Parquet grava como DOUBLE (perde a exatidão em silêncio).
    Converte para BIGINT: se não couber, a task falha em vez de gravar um número aproximado."""
    huge = [name for name, typ, *_ in con.execute(f"DESCRIBE {sql}").fetchall() if typ in ("HUGEINT", "UHUGEINT")]
    if not huge:
        return sql
    casts = ", ".join(f'CAST("{c}" AS BIGINT) AS "{c}"' for c in huge)
    return f"SELECT * REPLACE ({casts}) FROM ({sql})"


def build(database: str, table: str, load_date: str, lake: Path) -> dict:
    sql = recipe(database, table)
    log.info("gold.%s: rodando a receita pipelines/gold/%s/%s.sql", table, database, table)
    dt.date.fromisoformat(load_date)
    final = lake / "gold" / database / f"gold.{table}" / f"load_date={load_date}"
    staging = final.with_name(final.name + ".tmp")
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True)
    try:
        con = duckdb.connect()
        used = silver_views(con, lake / "silver" / database)
        target = (staging / "data.parquet").as_posix()
        con.execute(f"COPY ({parquet_safe(con, sql)}) TO '{target}' (FORMAT parquet, COMPRESSION zstd)")
        rows, = con.execute(f"SELECT COUNT(*) FROM read_parquet('{target}')").fetchone()
        columns = [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM read_parquet('{target}')").fetchall()]
        con.close()
        refs = {name.split(" AS ")[0].replace('"', "").lower() for name in duckdb.get_table_names(sql, qualified=True)}
        refs |= {t.rpartition(".")[2] for t in refs}   # nomes sem schema (search_path)
        manifest = {"table": f"gold.{table}", "recipe": f"pipelines/gold/{database}/{table}.sql", "load_date": load_date,
                    "rows": rows, "columns": columns,
                    "silver": {t: p for t, p in used.items() if t.lower() in refs or t.rpartition(".")[2].lower() in refs},
                    "loaded_at": dt.datetime.now().isoformat(timespec="seconds")}
        (staging / "_load.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        publish(staging, final)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    log.info("gold.%s: prata usada: %s", table, ", ".join(f"{t} ({p})" for t, p in manifest["silver"].items()) or "nenhuma")
    if rows == 0:
        log.warning("gold.%s: a receita devolveu 0 linhas", table)
    log.info("gold.%s: %d linhas gravadas em %s", table, rows, final.relative_to(lake).as_posix())
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Camada ouro: uma tabela de negócio a partir da prata.")
    parser.add_argument("--database", required=True, help="pasta da prata e das receitas (ex.: db_employees)")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--table", help="nome da receita (pipelines/gold/<banco>/<tabela>.sql)")
    group.add_argument("--list", action="store_true", help="lista as receitas do banco e sai")
    parser.add_argument("--load-date", default=dt.date.today().isoformat())
    parser.add_argument("--lake", type=Path, default=ROOT / "lake")
    args = parser.parse_args(argv)
    try:
        if args.list:
            print("\n".join(p.stem for p in sorted((RECIPES / args.database).glob("*.sql"))))
            return 0
        setup_logging()
        build(args.database, args.table, args.load_date, args.lake)
    except (RecipeError, duckdb.Error) as e:
        log.error("%s", e)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
