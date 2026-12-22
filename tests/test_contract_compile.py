"""Testes do compilador de contratos (passo 2): mesma entrada, mesma saída, em qualquer dialeto."""

import sys
from pathlib import Path

import pytest
import sqlglot
import yaml

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from contract_compile import ContractError, compile_contract, main, source_dialect  # noqa: E402

DIALECTS = ["postgres", "tsql", "duckdb", "databricks", "snowflake", "bigquery"]


def contract(quality: list, prop_quality: list | None = None) -> dict:
    return {"id": "t", "version": "1.0.0", "servers": [{"type": "postgresql", "schema": "s"}],
            "schema": [{"name": "t", "physicalName": "s.t", "quality": quality,
                        "properties": [{"name": "c", "logicalType": "integer", "required": True,
                                        "quality": prop_quality or []}]}]}


@pytest.mark.parametrize("dialect", DIALECTS)
def test_compiles_deterministically_and_parses_back(dialect):
    # Os contratos reais do projeto são compilados pelo CI (passo 3), não aqui: o teste não cresce com os bancos.
    c = contract([{"metric": "rowCount", "mustBeGreaterThan": 0}, {"type": "sql", "query": "SELECT COUNT(*) FROM s.t", "mustBe": 0}],
                 [{"metric": "nullValues", "mustBe": 0}])
    sql = compile_contract(c, dialect)
    assert sql == compile_contract(c, dialect)
    assert len(sqlglot.parse(sql, read=dialect)) == 2


@pytest.mark.parametrize("rule,fragment", [
    ({"metric": "rowCount", "mustBeGreaterThan": 0}, "CASE WHEN m.v > 0"),
    ({"metric": "nullValues", "mustBe": 0}, "WHERE c IS NULL"),
    ({"metric": "missingValues", "arguments": {"missingValues": ["", "n/a"]}, "mustBe": 0}, "c IN ('', 'n/a')"),
    ({"metric": "invalidValues", "arguments": {"validValues": [1, 2]}, "mustBe": 0}, "NOT c IN (1, 2)"),
    ({"metric": "duplicateValues", "mustBe": 0}, "HAVING COUNT(*) > 1"),
    ({"metric": "nullValues", "unit": "percent", "mustBeLessThan": 5}, "100.0 * x.v / NULLIF("),
    ({"type": "sql", "query": "SELECT COUNT(*) FROM s.t WHERE c < 0;", "mustBe": 0}, "COUNT(*) AS v"),
    ({"metric": "rowCount", "mustBeBetween": [1, 10]}, "m.v BETWEEN 1 AND 10"),
])
def test_each_rule_kind_compiles(rule, fragment):
    on_table = rule.get("metric") in ("rowCount", None)
    sql = compile_contract(contract([rule] if on_table else [], [] if on_table else [rule]))
    assert fragment in " ".join(sql.split())


def test_sql_rule_is_translated_from_the_server_dialect():
    c = contract([{"type": "sql", "query": "SELECT TOP 1 COUNT(*) FROM s.t", "mustBe": 0}])
    c["servers"][0]["type"] = "sqlserver"
    assert "LIMIT 1" in compile_contract(c, "duckdb")


@pytest.mark.parametrize("rule", [
    {"metric": "rowCount"},                                    # sem operador
    {"metric": "rowCount", "mustBe": 0, "mustNotBe": 1},       # dois operadores
    {"metric": "freshness", "mustBe": 0},                      # métrica desconhecida
    {"metric": "invalidValues", "mustBe": 0},                  # sem validValues nem pattern
    {"type": "custom", "engine": "soda"},                      # ferramenta externa
    {"type": "sql", "query": "SELECT a, b FROM s.t", "mustBe": 0},  # mais de uma coluna
])
def test_what_cannot_be_compiled_fails_loudly(rule):
    with pytest.raises(ContractError):
        compile_contract(contract([], [rule]))


def test_text_rules_are_documentation_not_checks():
    assert "qualidade" not in compile_contract(contract([{"type": "text", "description": "x"}]))


def test_cli(tmp_path, capsys):
    good = tmp_path / "ok.yaml"
    good.write_text(yaml.safe_dump(contract([{"metric": "rowCount", "mustBeGreaterThan": 0}])), encoding="utf-8")
    assert main([str(good)]) == 0 and "schema drift" in capsys.readouterr().out
    bad = tmp_path / "c.yaml"
    bad.write_text(yaml.safe_dump(contract([{"metric": "rowCount"}])), encoding="utf-8")
    assert main([str(bad)]) == 2


def test_files_mode_drops_nullability_and_length_but_checks_required_columns():
    c = contract([])
    c["schema"][0]["properties"][0]["logicalTypeOptions"] = {"maxLength": 4}
    flat = " ".join(compile_contract(c, "duckdb", files=True).split())
    assert "CASE WHEN c.is_nullable" not in flat and "character_maximum_length" not in flat
    assert "'obrigatorias.t' AS regra" in flat and "WHERE c IS NULL" in flat
    assert "obrigatorias" not in compile_contract(c, "duckdb")


def test_files_mode_marks_catalog_rules_as_not_portable():
    rule = {"id": "vol", "type": "sql", "severity": "error", "mustBeGreaterThan": 0,
            "query": "SELECT SUM(p.rows) FROM sys.partitions AS p WHERE p.object_id = OBJECT_ID('dbo.t')"}
    c = contract([rule])
    c["servers"][0]["type"] = "sqlserver"
    sql = compile_contract(c, "duckdb", files=True)
    assert "não portável" in sql and "sys.partitions" not in sql
    assert "sys.partitions" in compile_contract(c, "tsql")


def test_unsigned_integers_are_integers():
    from contract_compile import LOGICAL_TYPE
    assert "'utinyint'" in LOGICAL_TYPE and "'ubigint'" in LOGICAL_TYPE


def test_local_files_server_compiles_to_duckdb():
    c = {"servers": [{"server": "lake", "type": "local", "path": "lake/gold/x/*/*/data.parquet", "format": "parquet"}],
         "schema": [{"name": "t", "physicalName": "gold.t", "properties": [{"name": "id", "logicalType": "integer"}],
                     "quality": [{"id": "grao", "metric": "duplicateValues", "arguments": {"properties": ["id"]},
                                  "mustBe": 0, "severity": "error"}]}]}
    assert source_dialect(c) == "duckdb"
    assert "gold.t" in compile_contract(c, files=True)


def test_exclude_marks_dependent_rules_unmeasured_and_keeps_the_rest():
    c = {"servers": [{"server": "lake", "type": "local"}],
         "schema": [{"name": "a", "physicalName": "gold.a",
                     "properties": [{"name": "id", "required": True}, {"name": "pos", "required": True}],
                     "quality": [{"id": "usa_pos", "type": "sql", "query": "SELECT COUNT(*) FROM gold.a WHERE pos < 0", "mustBe": 0},
                                 {"id": "grao", "metric": "duplicateValues", "arguments": {"properties": ["id"]}, "mustBe": 0},
                                 {"id": "usa_b", "type": "sql", "query": "SELECT COUNT(*) FROM public.b", "mustBe": 0}]},
                    {"name": "b", "physicalName": "public.b", "properties": [{"name": "x", "required": True}],
                     "quality": [{"id": "b_linhas", "metric": "rowCount", "mustBeGreaterThan": 0}]}]}
    sql = compile_contract(c, files=True, exclude=frozenset({"gold.a.pos", "public.b"}))
    assert "não medida: gold.a.pos ausente" in sql and "não medida: public.b ausente" in sql
    assert sql.count("não medida") == 4                     # usa_pos, usa_b, obrigatorias.b, b_linhas
    assert "'grao'" in sql and '"pos" IS NULL' not in sql   # grao continua medida; obrigatorias.a sem a coluna ausente
