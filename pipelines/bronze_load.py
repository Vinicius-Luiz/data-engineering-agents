"""Carga bronze: copia UMA tabela de um contrato ODCS da origem para o lake, em Parquet.

Uma execução = uma tabela (no futuro, uma task do Airflow). O contrato diz de onde ler
(servers[0]: postgresql ou sqlserver) e o quê (as colunas de cada objeto do schema);
nada fora do contrato é copiado. A origem é só lida, com o usuário read-only do .env.

Destino, com partição por data de carga (rodar de novo no mesmo dia substitui a partição):
  lake/bronze/<database>/<schema.tabela>/load_date=AAAA-MM-DD/data.parquet
  lake/bronze/<database>/<schema.tabela>/load_date=AAAA-MM-DD/_load.json   (linhas, colunas, origem, horário)

Uso:
  python pipelines/bronze_load.py --contract contracts/db_employees/contract.odcs.yaml --list
  python pipelines/bronze_load.py --contract contracts/db_employees/contract.odcs.yaml --table salary [--load-date 2026-12-18]
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import os
import re
import shutil
import sys
import time
from pathlib import Path

import duckdb
import yaml

ROOT = Path(__file__).resolve().parent.parent
log = logging.getLogger("bronze_load")


def setup_logging() -> None:
    """Log na linha de comando (nível pela env LOG_LEVEL, padrão INFO). No Airflow, o root já tem handler e isto não faz nada."""
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO").upper(),
                        format="%(asctime)s %(levelname)-7s %(name)s | %(message)s", datefmt="%H:%M:%S")


class ContractError(Exception):
    """O contrato não diz o suficiente para a carga."""


def load_env(path: Path = ROOT / ".env") -> None:
    """Carrega o .env sem imprimir nada dele (mesmas regras do tools/db.ps1)."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\s*([A-Za-z_]\w*)\s*=\s*(.*?)\s*$", line)
        if not m:
            continue
        value = m.group(2)
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        else:
            value = re.sub(r"(^|\s+)#.*$", "", value).strip()
        if value:
            os.environ.setdefault(m.group(1), value)


def server(contract: dict) -> dict:
    srv = (contract.get("servers") or [{}])[0]
    if srv.get("type") not in ("postgresql", "sqlserver") or not srv.get("database"):
        raise ContractError("servers[0] precisa de type postgresql ou sqlserver e de database")
    return srv


def tables(contract: dict) -> dict[str, tuple[str, str, list[str]]]:
    """nome do objeto -> (schema, tabela, colunas do contrato)."""
    default_schema = server(contract).get("schema")
    out = {}
    for obj in contract.get("schema") or []:
        physical = obj.get("physicalName") or obj["name"]
        schema, _, table = physical.rpartition(".")
        schema = schema or default_schema
        columns = [p["name"] for p in obj.get("properties") or []]
        if not schema or not columns:
            raise ContractError(f"objeto '{obj['name']}' sem schema ou sem colunas")
        out[obj["name"]] = (schema, table, columns)
    return out


def select_sql(kind: str, schema: str, table: str, columns: list[str]) -> str:
    q = (lambda n: f'"{n}"') if kind == "postgresql" else (lambda n: f"[{n}]")
    return f"SELECT {', '.join(map(q, columns))} FROM {q(schema)}.{q(table)}"


# logicalType do contrato -> tipo DuckDB, para colunas que a origem entrega como texto sem ser texto.
CAST_TO = {"integer": "BIGINT", "number": "DOUBLE", "date": "DATE", "timestamp": "TIMESTAMP", "boolean": "BOOLEAN"}


def extract(con: duckdb.DuckDBPyConnection, srv: dict, schema: str, table: str, columns: list[str], target: Path,
            logical: dict[str, str]) -> None:
    """Grava a tabela em target (um arquivo Parquet), lendo a origem em streaming."""
    path = target.as_posix().replace("'", "''")
    if srv["type"] == "postgresql":
        con.execute("INSTALL postgres; LOAD postgres;")
        dsn = f"dbname={srv['database']}"   # host, porta, usuário e senha vêm de PGHOST/PGPORT/PGUSER/PGPASSWORD
        con.execute(f"ATTACH '{dsn}' AS src (TYPE postgres, READ_ONLY)")
        # Tipos que o DuckDB não conhece (ex.: DOMAIN do PostgreSQL) chegam como VARCHAR: volta ao tipo do contrato.
        source_types = dict(con.execute(f'SELECT column_name, column_type FROM (DESCRIBE src."{schema}"."{table}")').fetchall())
        exprs = []
        for c in columns:
            target_type = CAST_TO.get(logical.get(c, ""))
            exprs.append(f'CAST("{c}" AS {target_type}) AS "{c}"' if target_type and source_types.get(c) == "VARCHAR" else f'"{c}"')
        con.execute(f'COPY (SELECT {", ".join(exprs)} FROM src."{schema}"."{table}") TO \'{path}\' (FORMAT parquet, COMPRESSION zstd)')
    else:
        import pyarrow as pa
        from arrow_odbc import read_arrow_batches_from_odbc

        user = os.environ.get("SQLCMDUSER")
        auth = f"UID={user};PWD={os.environ.get('SQLCMDPASSWORD', '')}" if user else "Trusted_Connection=yes"
        conn = (f"Driver={{ODBC Driver 18 for SQL Server}};Server={os.environ.get('SQLCMDSERVER', 'localhost')};"
                f"Database={srv['database']};{auth};TrustServerCertificate=yes;ApplicationIntent=ReadOnly")
        batches = read_arrow_batches_from_odbc(query=select_sql("sqlserver", schema, table, columns),
                                               connection_string=conn, batch_size=50_000, max_text_size=1_000_000)
        reader = pa.RecordBatchReader.from_batches(batches.schema, batches)  # noqa: F841 (lido pelo DuckDB)
        con.execute(f"COPY (SELECT * FROM reader) TO '{path}' (FORMAT parquet, COMPRESSION zstd)")


def publish(staging: Path, final: Path) -> None:
    """Troca a partição final pela recém-gravada (idempotente: a partição do dia é substituída inteira)."""
    shutil.rmtree(final, ignore_errors=True)
    for attempt in range(10):   # no Windows, o antivírus pode segurar o arquivo recém-gravado
        try:
            staging.rename(final)
            return
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(0.5)


def load(contract_path: Path, table_name: str, load_date: str, lake: Path) -> dict:
    contract = yaml.safe_load(contract_path.read_text(encoding="utf-8"))
    srv, objects = server(contract), tables(contract)
    if table_name not in objects:
        raise ContractError(f"tabela '{table_name}' não está no contrato; use --list")
    schema, table, columns = objects[table_name]
    dt.date.fromisoformat(load_date)

    final = lake / "bronze" / srv["database"] / f"{schema}.{table}" / f"load_date={load_date}"
    log.info("%s.%s: lendo %d colunas de %s:%s", schema, table, len(columns), srv["type"], srv["database"])
    log.debug("colunas: %s", ", ".join(columns))
    staging = final.with_name(final.name + ".tmp")
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True)
    started = time.monotonic()
    try:
        con = duckdb.connect()
        obj = next(o for o in contract["schema"] if o["name"] == table_name)
        logical = {p["name"]: p.get("logicalType", "") for p in obj.get("properties") or []}
        extract(con, srv, schema, table, columns, staging / "data.parquet", logical)
        rows = con.execute(f"SELECT COUNT(*) FROM read_parquet('{(staging / 'data.parquet').as_posix()}')").fetchone()[0]
        con.close()
        manifest = {"table": f"{schema}.{table}", "contract": contract_path.as_posix(),
                    "contract_version": contract.get("version"), "source": f"{srv['type']}:{srv['database']}",
                    "load_date": load_date, "rows": rows, "columns": columns,
                    "loaded_at": dt.datetime.now().isoformat(timespec="seconds"),
                    "seconds": round(time.monotonic() - started, 1)}
        (staging / "_load.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        publish(staging, final)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    if rows == 0:
        log.warning("%s.%s: 0 linhas copiadas. A tabela da origem está vazia?", schema, table)
    log.info("%s.%s: %d linhas gravadas em %s (%.1fs)", schema, table, rows, final.relative_to(lake).as_posix(), manifest["seconds"])
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Carga bronze de uma tabela de um contrato ODCS (Parquet particionado).")
    parser.add_argument("--contract", required=True, type=Path, help="contrato ODCS (contracts/<banco>/contract.odcs.yaml)")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--table", help="nome do objeto no contrato (schema[].name)")
    group.add_argument("--list", action="store_true", help="lista as tabelas do contrato, uma por linha, e sai")
    parser.add_argument("--load-date", default=dt.date.today().isoformat(), help="partição (padrão: hoje)")
    parser.add_argument("--lake", type=Path, default=ROOT / "lake", help="raiz do lake (padrão: lake/)")
    args = parser.parse_args(argv)
    try:
        if args.list:
            contract = yaml.safe_load(args.contract.read_text(encoding="utf-8"))
            print("\n".join(tables(contract)))
            return 0
        setup_logging()
        load_env()
        load(args.contract, args.table, args.load_date, args.lake)
    except ContractError as e:
        log.error("%s", e)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
