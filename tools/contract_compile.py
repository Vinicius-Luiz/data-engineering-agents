"""Compila um contrato ODCS no SQL que confere se a plataforma o cumpre (passo 2: sem IA).

Mesmo contrato + mesmo dialeto = mesmo SQL, byte a byte. As checagens são montadas uma vez,
em SQL genérico, e o sqlglot traduz para o dialeto pedido (postgres, tsql, duckdb, databricks,
snowflake, bigquery...). Saem duas consultas, nesta ordem:

1. schema drift: uma linha por coluna diferente do contrato (vazio = conforme);
2. qualidade: uma linha por regra (regra, severidade, medido, esperado, passou).

Com --files, a tabela é um arquivo (Parquet do lake): arquivo não guarda nulidade nem tamanho, então o
drift compara só colunas e tipos, e cada tabela ganha a regra obrigatorias.<tabela> (nulos em colunas
required: true), para que a promessa continue conferida pelos dados. Regra type: sql que lê o catálogo da
origem (sys.partitions, pg_class...) sai como linha "não portável", com medido e passou nulos.

Com --exclude <schema.tabela[.coluna]> (repetível), as regras que dependem de um objeto que o drift já
mostrou ausente saem como "não medida", com medido e passou nulos: sem isso, uma tabela ou coluna que sumiu
derruba a consulta de qualidade inteira e nenhuma regra é medida.

Fora do escopo: PK/FK (o catálogo de chaves varia por plataforma; o contract-check confere à parte) e
regras type: custom. Limites do drift: no BigQuery o information_schema precisa do dataset na frente;
no Snowflake inteiros são NUMBER e aparecem como TIPO_MUDOU integer -> number.

Uso:
  python tools/contract_compile.py contracts/pagila/contract.odcs.yaml [--dialect duckdb] [--files] [--exclude s.t[.c]] [-o checks.sql]
"""

from __future__ import annotations

import argparse
import sys
from functools import reduce
from pathlib import Path

import yaml
from sqlglot import exp, parse_one
from sqlglot.dialects.dialect import Dialect

# Tipo de servidor ODCS -> dialeto sqlglot, quando os nomes diferem.
SERVER_DIALECT = {"postgresql": "postgres", "sqlserver": "tsql", "synapse": "tsql",
                  "local": "duckdb"}   # arquivos do lake local (Parquet) são lidos pelo DuckDB

OPERATORS = {"mustBe": "=", "mustNotBe": "<>", "mustBeGreaterThan": ">", "mustBeGreaterOrEqualTo": ">=",
             "mustBeLessThan": "<", "mustBeLessOrEqualTo": "<=", "mustBeBetween": "BETWEEN",
             "mustNotBeBetween": "NOT BETWEEN"}

# data_type do information_schema -> logicalType do ODCS. Padrões em minúsculas, válidos em qualquer plataforma.
LOGICAL_TYPE = """CASE
  WHEN LOWER(c.data_type) IN ('tinyint', 'smallint', 'int', 'integer', 'bigint', 'int2', 'int4', 'int8', 'int64',
                              'hugeint', 'byte', 'short', 'long', 'utinyint', 'usmallint', 'uinteger', 'ubigint',
                              'uhugeint') THEN 'integer'
  WHEN LOWER(c.data_type) LIKE 'numeric%' OR LOWER(c.data_type) LIKE 'decimal%' OR LOWER(c.data_type) LIKE 'number%'
    OR LOWER(c.data_type) LIKE 'float%' OR LOWER(c.data_type) LIKE 'double%'
    OR LOWER(c.data_type) IN ('real', 'money', 'smallmoney', 'bignumeric') THEN 'number'
  WHEN LOWER(c.data_type) = 'date' THEN 'date'
  WHEN LOWER(c.data_type) LIKE 'timestamp%' OR LOWER(c.data_type) LIKE 'datetime%' OR LOWER(c.data_type) = 'smalldatetime' THEN 'timestamp'
  WHEN LOWER(c.data_type) LIKE 'time%' THEN 'time'
  WHEN LOWER(c.data_type) IN ('boolean', 'bool', 'bit') THEN 'boolean'
  WHEN LOWER(c.data_type) LIKE 'array%' OR LOWER(c.data_type) LIKE '%[]' THEN 'array'
  WHEN LOWER(c.data_type) LIKE 'struct%' OR LOWER(c.data_type) LIKE 'map%' OR LOWER(c.data_type) IN ('json', 'jsonb', 'object', 'variant') THEN 'object'
  ELSE 'string' END"""


class ContractError(Exception):
    """O contrato pede algo que o compilador não sabe compilar. Nunca é ignorado em silêncio."""


def lit(value) -> str:
    return exp.convert(value).sql()


def source_dialect(contract: dict) -> str:
    kind = ((contract.get("servers") or [{}])[0]).get("type", "")
    name = SERVER_DIALECT.get(kind, kind)
    try:
        Dialect.get_or_raise(name)
    except ValueError:
        raise ContractError(f"tipo de servidor '{kind}' sem dialeto conhecido; use --source-dialect") from None
    return name


def tables(contract: dict, dialect: str):
    """(nome qualificado schema.tabela, objeto do contrato), para cada objeto do schema."""
    default_schema = ((contract.get("servers") or [{}])[0]).get("schema")
    for obj in contract.get("schema") or []:
        table = exp.to_table(obj.get("physicalName") or obj["name"], dialect=dialect)
        schema = table.db or default_schema
        if not schema:
            raise ContractError(f"objeto '{obj['name']}' sem schema (nem em physicalName, nem em servers)")
        yield f"{schema}.{table.name}", obj


def drift_sql(contract: dict, dialect: str, files: bool = False) -> exp.Expression:
    rows = [f"({lit(t.lower())}, {lit(p['name'].lower())}, {1 if p.get('required') and not files else 0}, "
            f"{lit(p.get('logicalType', 'string'))}, "
            f"{(not files and (p.get('logicalTypeOptions') or {}).get('maxLength')) or 'CAST(NULL AS INT)'})"
            for t, obj in tables(contract, dialect) for p in obj.get("properties") or []]
    if not rows:
        raise ContractError("o contrato não tem colunas para comparar")
    names = sorted({t.lower() for t, _ in tables(contract, dialect)})
    return parse_one(f"""
SELECT COALESCE(e.tabela, r.tabela) AS tabela, COALESCE(e.coluna, r.coluna) AS coluna,
       CASE WHEN r.coluna IS NULL THEN 'COLUNA_REMOVIDA' WHEN e.coluna IS NULL THEN 'COLUNA_NOVA'
            WHEN e.tipo <> r.tipo THEN 'TIPO_MUDOU' WHEN e.obrigatoria > r.obrigatoria THEN 'FICOU_NULLABLE'
            WHEN e.obrigatoria < r.obrigatoria THEN 'FICOU_NOT_NULL' ELSE 'TAMANHO_MUDOU' END AS mudanca,
       CASE WHEN r.coluna IS NULL OR e.tipo <> r.tipo OR e.obrigatoria > r.obrigatoria THEN 'error'
            WHEN e.coluna IS NULL OR e.obrigatoria < r.obrigatoria THEN 'info' ELSE 'warning' END AS severidade,
       e.tipo AS tipo_esperado, r.tipo AS tipo_real, e.tamanho AS tamanho_esperado, r.tamanho AS tamanho_real
  FROM (VALUES {', '.join(rows)}) AS e(tabela, coluna, obrigatoria, tipo, tamanho)
  FULL JOIN (
    SELECT LOWER(c.table_schema || '.' || c.table_name) AS tabela, LOWER(c.column_name) AS coluna,
           {'0' if files else "CASE WHEN c.is_nullable = 'NO' THEN 1 ELSE 0 END"} AS obrigatoria,
           {LOGICAL_TYPE} AS tipo, {'CAST(NULL AS INT)' if files else 'c.character_maximum_length'} AS tamanho
      FROM information_schema.columns AS c
     WHERE LOWER(c.table_schema || '.' || c.table_name) IN ({', '.join(map(lit, names))})
  ) AS r ON r.tabela = e.tabela AND r.coluna = e.coluna
 WHERE r.coluna IS NULL OR e.coluna IS NULL OR e.tipo <> r.tipo OR e.obrigatoria <> r.obrigatoria
    OR (e.tamanho IS NOT NULL AND (r.tamanho IS NULL OR e.tamanho <> r.tamanho))
 ORDER BY 1, 2""")


def measure(rule: dict, table: str, column: str | None, dialect: str) -> exp.Query:
    """Subconsulta de uma coluna, `v`, com o valor medido pela regra."""
    if rule.get("type") == "sql":
        query = parse_one(rule["query"].strip().rstrip(";"), dialect=dialect)
        if not isinstance(query, exp.Select) or len(query.selects) != 1:
            raise ContractError(f"regra '{rule.get('id')}': a query precisa ser um SELECT de uma coluna")
        query.selects[0].replace(exp.alias_(query.selects[0].unalias(), "v"))
        return query

    metric = rule.get("metric") or rule.get("rule")
    args = rule.get("arguments") or {}
    cols = args.get("properties") or ([column] if column else [])
    col = exp.to_identifier(cols[0]).sql() if cols else None
    if metric != "rowCount" and not col:
        raise ContractError(f"regra '{rule.get('id')}': {metric} precisa de coluna (regra na propriedade ou arguments.properties)")
    where = {
        "rowCount": None,
        "nullValues": f"{col} IS NULL",
        "missingValues": f"{col} IS NULL" + (f" OR {col} IN ({', '.join(map(lit, args['missingValues']))})"
                                            if args.get("missingValues") else ""),
        "invalidValues": (f"{col} IS NOT NULL AND {col} NOT IN ({', '.join(map(lit, args['validValues']))})"
                          if args.get("validValues") else
                          f"{col} IS NOT NULL AND NOT REGEXP_LIKE({col}, {lit(args['pattern'])})"
                          if args.get("pattern") else None),
    }
    if metric == "duplicateValues":
        keys = ", ".join(exp.to_identifier(c).sql() for c in cols)
        not_null = " AND ".join(f"{exp.to_identifier(c).sql()} IS NOT NULL" for c in cols)
        sql = (f"SELECT COALESCE(SUM(n - 1), 0) AS v FROM (SELECT COUNT(*) AS n FROM {table} WHERE {not_null} "
               f"GROUP BY {keys} HAVING COUNT(*) > 1) AS d")
    elif metric in where and (metric != "invalidValues" or where[metric]):
        sql = f"SELECT COUNT(*) AS v FROM {table}" + (f" WHERE {where[metric]}" if where[metric] else "")
    else:
        raise ContractError(f"regra '{rule.get('id')}': metric '{metric}' sem os argumentos necessários ou não suportada")
    if rule.get("unit") == "percent":
        sql = f"SELECT 100.0 * x.v / NULLIF((SELECT COUNT(*) FROM {table}), 0) AS v FROM ({sql}) AS x"
    return parse_one(sql, dialect=dialect)


def check(rule: dict, rule_id: str, sub: exp.Query) -> exp.Select:
    ops = [k for k in OPERATORS if k in rule]
    if len(ops) != 1:
        raise ContractError(f"regra '{rule_id}': precisa de exatamente um operador ({', '.join(OPERATORS)})")
    op, value = ops[0], rule[ops[0]]
    if "BETWEEN" in OPERATORS[op]:
        cond, expected = f"m.v {OPERATORS[op]} {lit(value[0])} AND {lit(value[1])}", f"{OPERATORS[op].lower()} {value[0]} e {value[1]}"
    else:
        cond, expected = f"m.v {OPERATORS[op]} {lit(value)}", f"{OPERATORS[op]} {value}"
    return exp.select(f"{lit(rule_id)} AS regra", f"{lit(rule.get('severity'))} AS severidade", "m.v AS medido",
                      f"{lit(expected)} AS esperado", f"CASE WHEN {cond} THEN 1 ELSE 0 END AS passou"
                      ).from_(sub.subquery("m"))


def uses_catalog(rule: dict, dialect: str) -> bool:
    """A regra lê o catálogo da origem (sys., pg_catalog, information_schema, OBJECT_ID): não existe num arquivo."""
    if rule.get("type") != "sql":
        return False
    query = parse_one(rule["query"], dialect=dialect)
    return (any(t.db.lower() in ("sys", "pg_catalog", "information_schema") for t in query.find_all(exp.Table))
            or any(f.name.upper() == "OBJECT_ID" for f in query.find_all(exp.Anonymous)))


def unmeasured(rule_id: str, severity, reason: str) -> exp.Select:
    return exp.select(f"{lit(rule_id)} AS regra", f"{lit(severity)} AS severidade", "CAST(NULL AS INT) AS medido",
                      f"{lit(reason)} AS esperado", "CAST(NULL AS INT) AS passou")


def depends_on(rule: dict, table: str, column: str | None, dialect: str, exclude: frozenset[str]) -> str | None:
    """O objeto excluído (ausente no drift) de que a regra depende, ou None."""
    if table.lower() in exclude:
        return table.lower()
    if rule.get("type") == "sql":
        query = parse_one(rule["query"], dialect=dialect)
        used = {f"{t.db}.{t.name}".lower() for t in query.find_all(exp.Table)}
        names = {c.name.lower() for c in query.find_all(exp.Column)}
        return next((x for x in sorted(exclude) if x in used or
                     (x.count(".") == 2 and x.rsplit(".", 1)[0] in used and x.rsplit(".", 1)[1] in names)), None)
    cols = (rule.get("arguments") or {}).get("properties") or ([column] if column else [])
    return next((f"{table}.{c}".lower() for c in cols if f"{table}.{c}".lower() in exclude), None)


def quality_sql(contract: dict, dialect: str, files: bool = False, exclude: frozenset[str] = frozenset()) -> exp.Expression | None:
    checks = []
    exclude = frozenset(x.lower() for x in exclude)
    for table, obj in tables(contract, dialect):
        required = [exp.to_identifier(p["name"]).sql() for p in obj.get("properties") or []
                    if p.get("required") and f"{table}.{p['name']}".lower() not in exclude]
        if files and table.lower() in exclude:
            checks.append(unmeasured(f"obrigatorias.{obj['name']}", "error", f"não medida: {table.lower()} ausente (drift)"))
        elif files and required:
            nulls = parse_one(f"SELECT COUNT(*) AS v FROM {table} WHERE {' OR '.join(f'{c} IS NULL' for c in required)}", dialect=dialect)
            checks.append(check({"mustBe": 0, "severity": "error"}, f"obrigatorias.{obj['name']}", nulls))
        scoped = [(r, None) for r in obj.get("quality") or []]
        scoped += [(r, p["name"]) for p in obj.get("properties") or [] for r in p.get("quality") or []]
        for rule, column in scoped:
            if rule.get("type") == "text":
                continue  # descrição para humanos, não é checagem
            if rule.get("type") == "custom":
                raise ContractError(f"regra '{rule.get('id')}': type custom é de ferramenta externa, não compila para SQL")
            rule_id = rule.get("id") or ".".join(filter(None, [obj["name"], column, rule.get("metric")]))
            if files and uses_catalog(rule, dialect):
                checks.append(unmeasured(rule_id, rule.get("severity"), "não portável: lê o catálogo da origem"))
                continue
            missing = exclude and depends_on(rule, table, column, dialect, exclude)
            if missing:
                checks.append(unmeasured(rule_id, rule.get("severity"), f"não medida: {missing} ausente (drift)"))
                continue
            checks.append(check(rule, rule_id, measure(rule, table, column, dialect)))
    return reduce(lambda a, b: exp.union(a, b, distinct=False), checks) if checks else None


def compile_contract(contract: dict, dialect: str | None = None, source: str | None = None, files: bool = False,
                     exclude: frozenset[str] = frozenset()) -> str:
    source = source or source_dialect(contract)
    target = dialect or source
    header = (f"-- contrato {contract.get('id')} v{contract.get('version')} ({contract.get('status')}) "
              f"· dialeto {target}{' · arquivos' if files else ''} · gerado por tools/contract_compile.py, não edite")
    parts = [("schema drift (vazio = conforme)", drift_sql(contract, source, files)),
             ("qualidade (uma linha por regra)", quality_sql(contract, source, files, exclude))]
    body = [f"-- {title}\n{q.sql(dialect=target, pretty=True)};" for title, q in parts if q is not None]
    return "\n\n".join([header, *body]) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Compila um contrato ODCS em SQL de checagem (sem IA).")
    ap.add_argument("contract", type=Path)
    ap.add_argument("-d", "--dialect", help="dialeto de saída do sqlglot (padrão: o do servidor do contrato)")
    ap.add_argument("--source-dialect", help="dialeto das queries type: sql (padrão: deduzido de servers[0].type)")
    ap.add_argument("--files", action="store_true", help="a tabela é arquivo (Parquet): drift sem nulidade/tamanho, nulos viram regra")
    ap.add_argument("--exclude", action="append", default=[], metavar="S.T[.C]",
                    help="tabela ou coluna ausente no drift: as regras que dependem dela saem como 'não medida'")
    ap.add_argument("-o", "--output", type=Path, help="grava o SQL neste arquivo em vez de imprimir")
    args = ap.parse_args(argv)
    try:
        contract = yaml.safe_load(args.contract.read_text(encoding="utf-8"))
        sql = compile_contract(contract, args.dialect, args.source_dialect, args.files, frozenset(args.exclude))
    except (OSError, ContractError, ValueError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 2
    if args.output:
        args.output.write_text(sql, encoding="utf-8")
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        print(sql, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
