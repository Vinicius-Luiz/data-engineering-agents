"""Testes da única lógica Python do SQL reviewer: as regras determinísticas.

O julgamento do LLM é avaliado pela skill eval-skills; aqui só o que é objetivo.
"""

import re
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from sql_rules import check, main, parse_sql  # noqa: E402

EVALS = ROOT / "evals" / "sql-review"
# casos.md: "## Caso NN · <dialeto>" seguido de um bloco ```sql
CASOS = dict(re.findall(r"^## Caso (\d+) .*?```sql\n(.*?)```", (EVALS / "casos.md").read_text(encoding="utf-8"), re.S | re.M))


def rules_for(sql: str, dialect: str | None = None) -> list[tuple[str, int, str]]:
    findings, _ = check(sql, "q.sql", dialect)
    return sorted((f.rule, f.line, f.severity) for f in findings)


def test_select_star_flagged_but_not_count_star_or_exists():
    assert rules_for("SELECT COUNT(*) FROM t WHERE EXISTS (SELECT * FROM u WHERE u.id = t.id)") == []
    assert ("SR001", 1, "warning") in rules_for("SELECT * FROM t")
    assert ("SR001", 1, "warning") in rules_for("SELECT t.* FROM t")


def test_cartesian_join_is_error_and_implicit_join_is_info():
    assert ("SR002", 1, "error") in rules_for("SELECT a FROM x, y")
    assert ("SR002", 1, "info") in rules_for("SELECT a FROM x, y WHERE x.id = y.id")
    assert rules_for("SELECT a FROM x JOIN y ON x.id = y.id") == []
    assert rules_for("SELECT a FROM x JOIN y USING (id)") == []
    assert rules_for("SELECT tag FROM t, UNNEST(t.tags) AS tag", "bigquery") == []


def test_implicit_join_whose_where_only_filters_is_still_cartesian():
    # O WHERE existe, mas não liga as tabelas (caso real de uma receita de frete por cliente).
    assert rules_for("SELECT o.id FROM orders o, customers c WHERE o.order_date >= '1997-01-01'") == [("SR002", 1, "error")]
    # Três tabelas, só uma ligada: a que sobrou é cartesiana.
    sql = "SELECT 1 FROM a, b, c WHERE a.id = b.a_id AND a.dt > '2020-01-01'"
    assert rules_for(sql) == [("SR002", 1, "error"), ("SR002", 1, "info")]
    # Coluna sem qualificador: incerto, não acusa cartesiano.
    assert rules_for("SELECT 1 FROM a, b WHERE id = b_id") == [("SR002", 1, "info")]


def test_several_loose_tables_in_one_query_are_one_finding():
    # Caso real de salesperson_orders_report.sql: duas tabelas soltas, uma causa só.
    findings, _ = check("SELECT 1 FROM soh,\n  person p,\n  salesperson sp\nWHERE soh.dt >= '2023-01-01'", "q.sql", None)
    assert [(f.rule, f.severity) for f in findings] == [("SR002", "error")]
    assert "`p`" in findings[0].message and "`sp`" in findings[0].message


def test_dml_without_where_reports_each_statement_on_its_line():
    sql = "DELETE FROM a;\n\nUPDATE b\nSET x = 1;\nDELETE FROM c WHERE id = 1;"
    assert rules_for(sql) == [("SR003", 1, "error"), ("SR003", 3, "error")]


def test_order_by_in_subquery_without_limit():
    assert [r[0] for r in rules_for("SELECT * FROM (SELECT a FROM t ORDER BY a) s")] == ["SR001", "SR004"]
    assert rules_for("SELECT a FROM (SELECT a FROM t ORDER BY a LIMIT 5) s") == []
    assert rules_for("SELECT a FROM t ORDER BY a") == []


def test_filters_not_in_and_like():
    assert [r[0] for r in rules_for("SELECT a FROM t WHERE UPPER(name) = 'X'")] == ["SR005"]
    assert rules_for("SELECT a FROM t WHERE LOWER(a.x) = LOWER(b.y)") == []
    assert [r[0] for r in rules_for("SELECT a FROM t WHERE a NOT IN (SELECT b FROM u)")] == ["SR006"]
    assert rules_for("SELECT a FROM t WHERE a NOT IN (1, 2)") == []
    assert [r[0] for r in rules_for("SELECT a FROM t WHERE n LIKE '%x'")] == ["SR007"]
    assert rules_for("SELECT a FROM t WHERE n LIKE 'x%'") == []


def test_line_numbers_are_absolute_and_bad_statement_does_not_block_others():
    assert rules_for("-- header\n\nSELECT a FROM t;\n\n\nSELECT\n  *\nFROM u;") == [("SR001", 7, "warning")]
    findings, notes = check("SELEC broken FROMM;\nDELETE FROM t;", "q.sql", None)
    assert [f.rule for f in findings] == ["SR003"] and "q.sql:1" in notes[0]


@pytest.mark.parametrize("dialect,sql", [
    ("snowflake", "SELECT a FROM t QUALIFY ROW_NUMBER() OVER (PARTITION BY a ORDER BY b) = 1"),
    ("bigquery", "SELECT a FROM `p.d.t` WHERE _PARTITIONDATE = '2024-01-01'"),
    ("tsql", "SELECT TOP 10 [a] FROM dbo.t WITH (NOLOCK)"),
    ("postgres", "SELECT a::int FROM t WHERE b ILIKE 'x%'"),
    ("spark", "SELECT a FROM t LATERAL VIEW EXPLODE(arr) e AS x"),
])
def test_dialect_specific_syntax_parses(dialect, sql):
    statements, errors = parse_sql(sql, dialect)
    assert errors == [] and len(statements) == 1


@pytest.mark.parametrize("case", yaml.safe_load((EVALS / "gabarito.yaml").read_text(encoding="utf-8"))["cases"],
                         ids=lambda c: c["case"])
def test_eval_cases_rule_items(case):
    """Os itens de gabarito com `rule` precisam ser achados pelas regras, sem LLM."""
    findings, _ = check(CASOS[case["case"]], f"caso_{case['case']}.sql", case.get("dialect"))
    for item in (e for e in case.get("expect", []) if "rule" in e):
        lo, hi = item.get("lines", [1, 10_000])
        assert any(f.rule == item["rule"] and lo <= f.line <= hi for f in findings), item
    if case.get("expect_none"):
        assert [f for f in findings if f.severity != "info"] == []


def test_cli_exit_codes(tmp_path):
    dml, clean = tmp_path / "dml.sql", tmp_path / "clean.sql"
    dml.write_text(CASOS["05"], encoding="utf-8")
    clean.write_text(CASOS["10"], encoding="utf-8")
    assert main([str(dml)]) == 1
    assert main([str(clean), "-d", "postgres"]) == 0
    assert main(["nao-existe.sql"]) == 2
