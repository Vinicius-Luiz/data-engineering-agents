"""Testes do compilador de contratos (passo 2): mesma entrada, mesma saída, em qualquer dialeto."""

import sys
from pathlib import Path

import pytest
import sqlglot
import yaml

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from contract_compile import ContractError, compile_contract, main  # noqa: E402

CONTRACTS = sorted([*ROOT.glob("examples/*/results/contract.odcs.yaml"), *ROOT.glob("evals/*/fixtures/*.odcs.yaml")])
DIALECTS = ["postgres", "tsql", "duckdb", "databricks", "snowflake", "bigquery"]


def contract(quality: list, prop_quality: list | None = None) -> dict:
    return {"id": "t", "version": "1.0.0", "servers": [{"type": "postgresql", "schema": "s"}],
            "schema": [{"name": "t", "physicalName": "s.t", "quality": quality,
                        "properties": [{"name": "c", "logicalType": "integer", "required": True,
                                        "quality": prop_quality or []}]}]}


@pytest.mark.parametrize("path", CONTRACTS, ids=lambda p: p.parent.name)
@pytest.mark.parametrize("dialect", DIALECTS)
def test_real_contracts_compile_deterministically_and_parse_back(path, dialect):
    c = yaml.safe_load(path.read_text(encoding="utf-8"))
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
    assert main([str(CONTRACTS[0])]) == 0 and "schema drift" in capsys.readouterr().out
    bad = tmp_path / "c.yaml"
    bad.write_text(yaml.safe_dump(contract([{"metric": "rowCount"}])), encoding="utf-8")
    assert main([str(bad)]) == 2
