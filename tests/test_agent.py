import json
from pathlib import Path

from agents.sql_reviewer.agent import load_settings, parse_llm_findings, review
from agents.sql_reviewer.cli import main
from agents.sql_reviewer.tools import describe_sql, make_sql_tools
from core.llm import FakeProvider, LLMResponse, ToolCall
from core.tools import ToolRegistry

FIXTURES = Path(__file__).parents[1] / "agents" / "sql_reviewer" / "evals" / "fixtures"


def settings(**kw):
    return load_settings(Path("nao-existe.yaml"), **kw)


def test_workflow_merges_rule_and_llm_findings():
    llm_json = json.dumps({"findings": [
        {"line": 9, "severity": "error", "category": "correctness",
         "message": "Filtro no WHERE anula o LEFT JOIN.", "suggestion": "Mova para o ON.", "confidence": 0.9},
        {"line": 3, "severity": "warning", "category": "readability", "message": "baixa confiança", "confidence": 0.2},
    ]})
    fake = FakeProvider([LLMResponse(llm_json)])
    report = review([FIXTURES / "02_left_join_filter_in_where.sql"], settings(dialect="snowflake"), provider=fake)

    assert [(f.rule, f.line) for f in report.findings] == [("LLM-correctness", 9)]  # o de confiança 0.2 caiu
    prompt = fake.calls[0]["messages"][0]["content"]
    assert "   9 | WHERE o.order_date" in prompt  # SQL numerado
    assert "snowflake" in fake.calls[0]["system"]
    assert fake.calls[0]["tools"] is None  # workflow não usa ferramentas


def test_rule_findings_are_sent_to_llm_so_it_does_not_repeat_them():
    fake = FakeProvider()
    review([FIXTURES / "01_select_star_cartesian.sql"], settings(), provider=fake)
    assert "SR001" in fake.calls[0]["messages"][0]["content"]


def test_llm_output_is_sanitized():
    text = '{"findings": [{"file": "../../etc/passwd", "line": 999, "severity": "fatal", "category": "weird", "message": "x"}]}'
    [f], _ = parse_llm_findings(text, "a.sql", max_line=10, min_confidence=0.5)
    assert (f.file, f.line, f.severity, f.category) == ("a.sql", 10, "info", "correctness")


def test_bad_llm_json_becomes_note_not_crash():
    report = review([FIXTURES / "10_postgres_clean.sql"], settings(), provider=FakeProvider([LLMResponse("desculpe")]))
    assert report.findings == [] and any("ignorada" in n for n in report.notes)


def test_agent_mode_uses_tools_inside_sandbox():
    final = json.dumps({"findings": [{"line": 6, "severity": "error", "category": "cardinality",
                                      "message": "dim_customer_addresses tem N linhas por cliente.", "confidence": 0.95}]})
    fake = FakeProvider([
        LLMResponse("", [ToolCall("1", "find_table_definition", {"table": "analytics.dim_customer_addresses"})], stop_reason="tool_calls"),
        LLMResponse("", [ToolCall("2", "read_file", {"path": "dim_customer_addresses.sql"})], stop_reason="tool_calls"),
        LLMResponse(final),
    ])
    report = review([FIXTURES / "11_join_needs_context.sql"], settings(mode="agent"), provider=fake)
    assert [f.category for f in report.findings] == ["cardinality"]
    tool_results = [m["content"] for m in fake.calls[2]["messages"] if m["role"] == "tool"]
    assert "dim_customer_addresses.sql" in tool_results[0]
    assert "PRIMARY KEY (customer_id, address_id)" in tool_results[1]
    assert {t["name"] for t in fake.calls[0]["tools"]} >= {"read_file", "find_table_definition", "analyze_sql_file"}


def test_sql_tools_describe_structure():
    info = describe_sql((FIXTURES / "03_fanout_sum_after_join.sql").read_text(), "snowflake")
    st = info["statements"][0]
    assert st["tables"] == ["analytics.order_items AS oi", "analytics.orders AS o"]
    assert st["joins"][0]["condition"] == "oi.order_id = o.order_id"
    reg = ToolRegistry(make_sql_tools(FIXTURES, "snowflake"))
    assert reg.execute("read_file", {"path": "../../agent.py"})[1] is True


def test_cli_no_llm_exit_codes(tmp_path, capsys):
    assert main(["review", str(FIXTURES / "05_dml_without_where.sql"), "--no-llm", "-f", "json"]) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["summary"]["error"] == 2
    assert main(["review", str(FIXTURES / "10_postgres_clean.sql"), "--no-llm", "-d", "postgres"]) == 0
    md = tmp_path / "r.md"
    assert main(["review", str(FIXTURES), "--no-llm", "--fail-on", "never", "-f", "markdown", "-o", str(md)]) == 0
    assert "**12** arquivo(s)" in md.read_text(encoding="utf-8")


def test_collect_files_include_exclude(tmp_path):
    from agents.sql_reviewer.agent import collect_files

    for rel in ("a.sql", "sub/b.sql", "evals/c.sql", ".venv/d.sql", "notes.txt"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text("SELECT 1")
    s = settings()
    found = collect_files([tmp_path], s["include"], s["exclude"])
    assert sorted(f.relative_to(tmp_path).as_posix() for f, _ in found) == ["a.sql", "sub/b.sql"]
