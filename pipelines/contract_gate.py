"""Portão de qualidade: confere UMA camada do lake contra o seu contrato e diz se a próxima camada pode rodar.

Roda o SQL do tools/contract_compile.py (dialeto duckdb, modo arquivos) sobre a carga mais recente de cada
tabela da camada. Sem IA: a mesma regra dá sempre o mesmo veredito. Quem investiga uma falha é o humano,
com o contract-triage.

Bloqueia (código 1):
  - drift de severidade error (coluna ou tabela que sumiu, tipo que mudou);
  - regra de severidade error que falhou, salvo se o id dela aparece no description.limitations do contrato
    (problema conhecido, já com o humano).
Só avisa: regras warning, regras conhecidas e regras não medidas (as que leem o catálogo da origem).

Uso:
  python pipelines/contract_gate.py --contract contracts/db_employees/contract.odcs.yaml --layer silver
  python pipelines/contract_gate.py --contract contracts/db_employees/gold --layer gold --database db_employees   (pasta: um contrato por tabela)
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import duckdb
import yaml

from bronze_load import ROOT, ContractError, setup_logging
from gold_build import silver_views

sys.path.insert(0, str(ROOT / "tools"))
from contract_compile import drift_sql, quality_sql, source_dialect  # noqa: E402

log = logging.getLogger("contract_gate")


def connect(lake: Path, layer: str, database: str) -> duckdb.DuckDBPyConnection:
    """Uma view por tabela da camada (e, no ouro, também da prata de que ele nasce), com o nome da origem."""
    root = lake / layer / database
    if not root.is_dir():
        raise ContractError(f"sem camada {layer} para '{database}' em {root}")
    con = duckdb.connect()
    for folder in ([lake / "silver" / database] if layer == "gold" else []) + [root]:
        if folder.is_dir():
            silver_views(con, folder)   # serve para qualquer camada: monta a carga mais recente de cada tabela
    return con


def gate(contract_path: Path, layer: str, database: str | None, lake: Path) -> tuple[bool, list[tuple[int, str]]]:
    """Confere a camada e loga cada achado no seu nível: INFO passou, WARNING não bloqueia, ERROR bloqueia."""
    contract = yaml.safe_load(contract_path.read_text(encoding="utf-8"))
    database = database or contract["servers"][0]["database"]
    known = str((contract.get("description") or {}).get("limitations") or "")
    source = source_dialect(contract)   # regras type: sql vêm no dialeto da origem (ex.: ISNULL do T-SQL) e são traduzidas
    con = connect(lake, layer, database)
    found: list[tuple[int, str]] = []

    def note(level: int, msg: str) -> None:
        found.append((level, msg))
        log.log(level, msg)

    log.info("conferindo %s/%s contra %s v%s", layer, database, contract_path.name, contract.get("version"))
    drift = con.execute(drift_sql(contract, source, files=True).sql(dialect="duckdb")).fetchall()
    missing = set()
    for tabela, coluna, mudanca, severidade, *_ in drift:
        note(logging.ERROR if severidade == "error" else logging.WARNING, f"drift {tabela}.{coluna}: {mudanca}")
        if mudanca == "COLUNA_REMOVIDA":
            missing.add(f"{tabela}.{coluna}")
    if not drift:
        log.info("drift: nenhum (colunas e tipos conferem)")
    # Tabela inteira ausente: as regras que dependem dela saem como "não medida" em vez de derrubar a consulta.
    present = {f"{s}.{t}".lower() for s, t in con.execute(
        "SELECT table_schema, table_name FROM information_schema.tables").fetchall()}
    missing |= {m.rsplit(".", 1)[0] for m in missing if m.rsplit(".", 1)[0] not in present}

    query = quality_sql(contract, source, files=True, exclude=frozenset(missing))
    for regra, severidade, medido, esperado, passou in con.execute(query.sql(dialect="duckdb")).fetchall() if query else []:
        if passou == 1:
            note(logging.INFO, f"passou: {regra}")
        elif passou is None:
            note(logging.INFO, f"não medida: {regra} ({esperado})")
        elif severidade == "error" and regra not in known:
            note(logging.ERROR, f"falhou: {regra}: medido {medido}, esperado {esperado}")
        else:
            motivo = "problema conhecido (limitations)" if regra in known else f"severidade {severidade}"
            note(logging.WARNING, f"falhou: {regra}: medido {medido}, esperado {esperado}. {motivo}, não bloqueia")
    ok = not any(level == logging.ERROR for level, _ in found)
    counts = {name: sum(1 for level, _ in found if level == lv) for name, lv in
              (("bloqueiam", logging.ERROR), ("avisos", logging.WARNING))}
    if ok:
        log.info("PASSOU: %s/%s %s (%d avisos)", layer, database, contract_path.name, counts["avisos"])
    else:
        log.error("BLOQUEADO: %s/%s %s (falhas que bloqueiam: %d, avisos: %d). Investigue com o contract-triage",
                  layer, database, contract_path.name, counts["bloqueiam"], counts["avisos"])
    return ok, found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Portão de qualidade de uma camada do lake (contrato ODCS).")
    parser.add_argument("--contract", required=True, type=Path, help="contrato ODCS, ou pasta deles (contracts/<banco>/gold/)")
    parser.add_argument("--layer", required=True, choices=["bronze", "silver", "gold"])
    parser.add_argument("--database", help="pasta do banco no lake (padrão: servers[0].database do contrato)")
    parser.add_argument("--lake", type=Path, default=ROOT / "lake")
    args = parser.parse_args(argv)
    setup_logging()
    paths = sorted(args.contract.glob("*.odcs.yaml")) if args.contract.is_dir() else [args.contract]
    if not paths:
        log.error("nenhum contrato em %s", args.contract)
        return 2
    try:
        ok = all([gate(p, args.layer, args.database, args.lake)[0] for p in paths])   # lista: confere todos, não para no 1º
    except ContractError as e:
        log.error("%s", e)
        return 2
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
