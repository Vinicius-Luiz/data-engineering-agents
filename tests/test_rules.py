import pytest

from agents.sql_reviewer.rules import parse_sql, run_rules


def rules_for(sql: str, dialect: str | None = None) -> list[tuple[str, int, str]]:
    findings, _ = run_rules(sql, "q.sql", dialect)
    return sorted((f.rule, f.line, f.severity) for f in findings)


def test_select_star_flagged_but_not_count_star_or_exists():
    sql = "SELECT COUNT(*) FROM t WHERE EXISTS (SELECT * FROM u WHERE u.id = t.id)"
    assert rules_for(sql) == []
    assert ("SR001", 1, "warning") in rules_for("SELECT * FROM t")
    assert ("SR001", 1, "warning") in rules_for("SELECT t.* FROM t")


def test_cartesian_join_is_error_and_implicit_join_is_info():
    assert ("SR002", 1, "error") in rules_for("SELECT a FROM x, y")
    assert ("SR002", 1, "info") in rules_for("SELECT a FROM x, y WHERE x.id = y.id")
    assert rules_for("SELECT a FROM x JOIN y ON x.id = y.id") == []
    assert rules_for("SELECT a FROM x JOIN y USING (id)") == []


def test_unnest_is_not_a_cartesian_join():
    assert rules_for("SELECT tag FROM t, UNNEST(t.tags) AS tag", "bigquery") == []


def test_dml_without_where_reports_each_statement_on_its_line():
    sql = "DELETE FROM a;\n\nUPDATE b\nSET x = 1;\nDELETE FROM c WHERE id = 1;"
    assert rules_for(sql) == [("SR003", 1, "error"), ("SR003", 3, "error")]


def test_order_by_in_subquery_without_limit():
    assert [r[0] for r in rules_for("SELECT * FROM (SELECT a FROM t ORDER BY a) s")] == ["SR001", "SR004"]
    assert rules_for("SELECT a FROM (SELECT a FROM t ORDER BY a LIMIT 5) s") == []
    assert rules_for("SELECT a FROM t ORDER BY a") == []


def test_function_on_filtered_column():
    assert [r[0] for r in rules_for("SELECT a FROM t WHERE UPPER(name) = 'X'")] == ["SR005"]
    assert rules_for("SELECT a FROM t WHERE name = UPPER('x')") == []
    assert rules_for("SELECT a FROM t WHERE LOWER(a.x) = LOWER(b.y)") == []


def test_not_in_subquery_and_leading_wildcard():
    assert [r[0] for r in rules_for("SELECT a FROM t WHERE a NOT IN (SELECT b FROM u)")] == ["SR006"]
    assert rules_for("SELECT a FROM t WHERE a NOT IN (1, 2)") == []
    assert [r[0] for r in rules_for("SELECT a FROM t WHERE n LIKE '%x'")] == ["SR007"]
    assert rules_for("SELECT a FROM t WHERE n LIKE 'x%'") == []


def test_line_numbers_are_absolute_in_file():
    sql = "-- header\n\nSELECT a FROM t;\n\n\nSELECT\n  *\nFROM u;"
    assert rules_for(sql) == [("SR001", 7, "warning")]


def test_bad_statement_does_not_block_the_others():
    sql = "SELEC broken FROMM;\nDELETE FROM t;"
    findings, notes = run_rules(sql, "q.sql", None)
    assert [f.rule for f in findings] == ["SR003"]
    assert len(notes) == 1 and "q.sql:1" in notes[0]


def test_disabled_rules_are_skipped():
    findings, _ = run_rules("SELECT * FROM t", "q.sql", None, disabled={"SR001"})
    assert findings == []


@pytest.mark.parametrize(
    "dialect,sql",
    [
        ("snowflake", "SELECT a FROM t QUALIFY ROW_NUMBER() OVER (PARTITION BY a ORDER BY b) = 1"),
        ("bigquery", "SELECT a FROM `p.d.t` WHERE _PARTITIONDATE = '2024-01-01'"),
        ("tsql", "SELECT TOP 10 [a] FROM dbo.t WITH (NOLOCK)"),
        ("postgres", "SELECT a::int FROM t WHERE b ILIKE 'x%'"),
        ("spark", "SELECT a FROM t LATERAL VIEW EXPLODE(arr) e AS x"),
    ],
)
def test_dialect_specific_syntax_parses(dialect, sql):
    result = parse_sql(sql, dialect)
    assert result.errors == [] and len(result.statements) == 1
