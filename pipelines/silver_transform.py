"""Camada prata: limpa UMA tabela da bronze pelo padrão do lake (docs/padrao-lake.md) e grava em lake/silver.

Uma execução = uma tabela (futura task do Airflow, depois da task bronze da mesma tabela). Lê a carga
mais recente da bronze e aplica as regras fixas do padrão, iguais em toda tabela. Nomes de tabela e
coluna não mudam: o mesmo contrato confere origem, bronze e prata.

  lake/silver/<database>/<schema.tabela>/load_date=<a da bronze>/data.parquet
  lake/silver/<database>/<schema.tabela>/load_date=<a da bronze>/_load.json   (linhas e o que cada regra mudou)

Uso:
  python pipelines/silver_transform.py --contract contracts/db_employees/contract.odcs.yaml --list
  python pipelines/silver_transform.py --contract contracts/db_employees/contract.odcs.yaml --table salary
"""

from __future__ import annotations

import argparse
import datetime as dt
import decimal
import json
import logging
import shutil
import sys
from pathlib import Path

import polars as pl
import yaml

from bronze_load import ROOT, ContractError, publish, server, setup_logging, tables

log = logging.getLogger("silver_transform")

UNSIGNED = {pl.UInt8: pl.Int16, pl.UInt16: pl.Int32, pl.UInt32: pl.Int64, pl.UInt64: pl.Int64}


class DuplicateKeyError(Exception):
    """Regra 9: PK duplicada faz a task falhar."""


def latest_partition(table_dir: Path) -> Path:
    parts = sorted(p for p in table_dir.glob("load_date=*") if p.is_dir() and not p.name.endswith(".tmp"))
    if not parts:
        raise ContractError(f"sem carga em {table_dir}")
    return parts[-1]


def money_scale(prop: dict) -> int | None:
    """Casas decimais de uma coluna com logicalTypeOptions.multipleOf = 10^-k no contrato (ex.: 0.01 -> 2)."""
    step = (prop.get("logicalTypeOptions") or {}).get("multipleOf")
    if not step:
        return None
    exp = decimal.Decimal(str(step)).normalize().as_tuple()
    return -exp.exponent if exp.digits == (1,) and exp.exponent < 0 else None


def clean(df: pl.DataFrame, required: frozenset[str] = frozenset(),
          scales: dict[str, int] | None = None) -> tuple[pl.DataFrame, dict]:
    """Regras 1, 2, 4, 5, 7, 8 e 11 do padrão. Devolve a tabela limpa e quantos valores cada regra mudou.
    `required`: colunas que o contrato promete não nulas; nelas o vazio fica vazio (regra 2).
    `scales`: colunas com casas exatas no contrato (multipleOf); ponto flutuante nelas vira DECIMAL (regra 11)."""
    scales = scales or {}
    changes: dict[str, int] = {}
    exprs = []
    for name, dtype in df.schema.items():
        col = pl.col(name)
        if dtype == pl.String:
            stripped = col.str.strip_chars(" ")   # só espaços: quebra de linha é conteúdo (ex.: HTML)
            changes[f"{name}: espacos_nas_pontas"] = int(df.select((col != stripped).sum()).item() or 0)   # regra 1
            if name in required:                                                                           # regra 2: o contrato vence
                exprs.append(stripped.alias(name))
                continue
            changes[f"{name}: vazio_para_nulo"] = int(df.select((stripped == "").sum()).item() or 0)       # regra 2
            exprs.append(pl.when(stripped == "").then(None).otherwise(stripped).alias(name))               # regra 3: 'NULL' fica
        elif isinstance(dtype, pl.Datetime) and dtype.time_zone:
            exprs.append(col.dt.convert_time_zone("UTC").dt.replace_time_zone(None).alias(name))           # regra 4
            changes[f"{name}: fuso_para_utc"] = df.height
        elif dtype in (pl.Float32, pl.Float64) and name in scales:                                         # regra 11
            k = scales[name]
            exprs.append(col.cast(pl.Float64).round(k).cast(pl.Decimal(18, k)).alias(name))
            changes[f"{name}: ponto_flutuante_para_decimal"] = df.height
        elif dtype in UNSIGNED:
            exprs.append(col.cast(UNSIGNED[dtype]).alias(name))                                            # regra 7
        else:
            exprs.append(col)                                                                              # regras 5, 6 e 8
    return df.select(exprs), {k: v for k, v in changes.items() if v}


def transform(contract_path: Path, table_name: str, lake: Path) -> dict:
    contract = yaml.safe_load(contract_path.read_text(encoding="utf-8"))
    srv, objects = server(contract), tables(contract)
    if table_name not in objects:
        raise ContractError(f"tabela '{table_name}' não está no contrato; use --list")
    schema, table, _ = objects[table_name]
    obj = next(o for o in contract["schema"] if o["name"] == table_name)
    pk = [p["name"] for p in sorted((p for p in obj["properties"] if p.get("primaryKey")),
                                    key=lambda p: p.get("primaryKeyPosition", 0))]

    bronze = latest_partition(lake / "bronze" / srv["database"] / f"{schema}.{table}")   # regra 10
    log.info("%s.%s: lendo a bronze %s", schema, table, bronze.name)
    required = frozenset(p["name"] for p in obj["properties"] if p.get("required"))
    scales = {p["name"]: k for p in obj["properties"] if (k := money_scale(p)) is not None}
    df, changes = clean(pl.read_parquet(bronze / "data.parquet"), required, scales)
    if pk:
        duplicated = df.height - df.select(pk).unique().height
        if duplicated:
            raise DuplicateKeyError(f"{schema}.{table}: {duplicated} linhas com PK {pk} repetida na bronze {bronze.name}")
    for rule, n in changes.items():
        log.info("%s.%s: padrão do lake, %s: %d valores", schema, table, rule, n)
    if not changes:
        log.info("%s.%s: nenhuma regra do padrão mudou valores", schema, table)

    final = lake / "silver" / srv["database"] / f"{schema}.{table}" / bronze.name
    staging = final.with_name(final.name + ".tmp")
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True)
    try:
        df.write_parquet(staging / "data.parquet", compression="zstd")
        manifest = {"table": f"{schema}.{table}", "contract": contract_path.as_posix(),
                    "contract_version": contract.get("version"), "source": f"bronze/{bronze.name}",
                    "load_date": bronze.name.removeprefix("load_date="), "rows": df.height, "columns": df.columns,
                    "changes": changes, "loaded_at": dt.datetime.now().isoformat(timespec="seconds"),
                    "standard": "docs/padrao-lake.md"}
        (staging / "_load.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        publish(staging, final)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    log.info("%s.%s: %d linhas gravadas em %s", schema, table, df.height, final.relative_to(lake).as_posix())
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Camada prata de uma tabela do contrato (padrão do lake).")
    parser.add_argument("--contract", required=True, type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--table", help="nome do objeto no contrato (schema[].name)")
    group.add_argument("--list", action="store_true", help="lista as tabelas do contrato e sai")
    parser.add_argument("--lake", type=Path, default=ROOT / "lake")
    args = parser.parse_args(argv)
    try:
        if args.list:
            print("\n".join(tables(yaml.safe_load(args.contract.read_text(encoding="utf-8")))))
            return 0
        setup_logging()
        transform(args.contract, args.table, args.lake)
    except (ContractError, DuplicateKeyError) as e:
        log.error("%s", e)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
