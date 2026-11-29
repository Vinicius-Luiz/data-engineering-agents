import json
from pathlib import Path

import pytest

from core.config import ConfigError, deep_merge, load_config
from core.llm import AnthropicProvider, DeepSeekProvider, FakeProvider, LLMResponse, ToolCall
from core.loop import run_agent
from core.output import Finding, Report, dedupe, to_github_annotations, to_json, to_markdown
from core.structured import StructuredOutputError, extract_json
from core.tools import Tool, ToolRegistry
from core.tools.files import SandboxError, make_file_tools, resolve_inside


# --- structured --------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    ['{"findings": []}', '```json\n{"findings": []}\n```', 'Aqui está:\n{"findings": []}\nFim.'],
)
def test_extract_json_tolerates_wrapping(text):
    assert extract_json(text) == {"findings": []}


def test_extract_json_raises_without_json():
    with pytest.raises(StructuredOutputError):
        extract_json("nada aqui")


# --- output ------------------------------------------------------------------


def f(line=1, rule="SR001", sev="warning", cat="maintainability", src="rule"):
    return Finding("a.sql", line, sev, rule, cat, "msg", "fix", src)


def test_dedupe_keeps_distinct_statements_and_drops_llm_echo():
    items = [f(2, "SR003", "error", "correctness"), f(4, "SR003", "error", "correctness"),
             f(3, "LLM-correctness", "warning", "correctness", "llm")]
    kept = dedupe(items)
    assert sorted(k.line for k in kept) == [2, 4]


def test_report_filters_and_renders():
    r = Report("X", [f(1, sev="info"), f(5, "SR002", "error", "cardinality")], ["a.sql"])
    assert [x.rule for x in r.filtered("warning")] == ["SR002"]
    assert r.has_at_least("error")
    assert json.loads(to_json(r))["summary"] == {"info": 1, "warning": 0, "error": 1}
    assert "a.sql:5" in to_markdown(r)
    assert to_github_annotations(r, "error").startswith("::error file=a.sql,line=5")


def test_invalid_severity_becomes_info():
    assert Finding("a", 0, "critical", "r", "c", "m").severity == "info"


# --- config ------------------------------------------------------------------


def test_deep_merge_ignores_none_and_merges_nested():
    assert deep_merge({"a": 1, "b": {"x": 1, "y": 2}}, {"a": None, "b": {"y": 3}}) == {"a": 1, "b": {"x": 1, "y": 3}}


def test_load_config_validates(tmp_path: Path):
    base = tmp_path / "d.yaml"
    base.write_text("mode: workflow\nmin_severity: info\n")
    assert load_config(base, None, {"mode": "agent"})["mode"] == "agent"
    with pytest.raises(ConfigError):
        load_config(base, None, {"min_severity": "critical"})


# --- tools / sandbox ---------------------------------------------------------


def test_sandbox_blocks_escape_and_secrets(tmp_path: Path):
    (tmp_path / "q.sql").write_text("SELECT 1")
    (tmp_path / ".env").write_text("SECRET=1")
    assert resolve_inside(tmp_path, "q.sql").name == "q.sql"
    for bad in ("../outside.sql", ".env", "sub/../../x.sql"):
        with pytest.raises(SandboxError):
            resolve_inside(tmp_path, bad)


def test_file_tools_list_and_read(tmp_path: Path):
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "b.sql").write_text("SELECT 1\nFROM t")
    (tmp_path / "notes.txt").write_text("x")
    reg = ToolRegistry(make_file_tools(tmp_path))
    listed, err = reg.execute("list_files", {})
    assert not err and json.loads(listed) == ["sub/b.sql"]
    text, err = reg.execute("read_file", {"path": "sub/b.sql", "start_line": 2})
    assert not err and text.strip() == "2 | FROM t"
    text, err = reg.execute("read_file", {"path": "notes.txt"})
    assert err and "Só é permitido" in text


def test_registry_turns_errors_into_feedback():
    reg = ToolRegistry([Tool("boom", "d", {"type": "object"}, lambda: 1 / 0)])
    assert reg.execute("boom", {})[1] is True
    assert reg.execute("nope", {})[1] is True
    assert reg.execute("boom", {"unexpected": 1})[1] is True


# --- loop --------------------------------------------------------------------


def test_loop_executes_tools_until_model_stops():
    calls = []
    reg = ToolRegistry([Tool("echo", "d", {"type": "object"}, lambda text: calls.append(text) or f"eco:{text}")])
    fake = FakeProvider([
        LLMResponse("", [ToolCall("1", "echo", {"text": "oi"})], stop_reason="tool_calls"),
        LLMResponse("pronto"),
    ])
    result = run_agent(fake, "sys", "tarefa", reg)
    assert result.text == "pronto" and calls == ["oi"] and result.iterations == 2
    tool_msg = fake.calls[1]["messages"][-1]
    assert tool_msg == {"role": "tool", "tool_call_id": "1", "name": "echo", "content": "eco:oi"}


def test_loop_respects_iteration_limit_and_forces_final_answer():
    reg = ToolRegistry([Tool("noop", "d", {"type": "object"}, lambda: "ok")])

    def always_tool(system, messages, tools):
        if tools is None:
            return LLMResponse('{"findings": []}')
        return LLMResponse("", [ToolCall(str(len(messages)), "noop", {})], stop_reason="tool_calls")

    result = run_agent(FakeProvider(always_tool), "sys", "t", reg, max_iterations=3)
    assert result.stopped_by_limit and result.text == '{"findings": []}'
    assert sum(1 for s in result.steps if s.kind == "tool") == 3


# --- conversão de mensagens entre provedores ----------------------------------

HISTORY = [
    {"role": "user", "content": "revise"},
    {"role": "assistant", "content": "vou ler", "tool_calls": [ToolCall("t1", "read_file", {"path": "a.sql"}),
                                                              ToolCall("t2", "list_files", {})]},
    {"role": "tool", "tool_call_id": "t1", "name": "read_file", "content": "SELECT 1"},
    {"role": "tool", "tool_call_id": "t2", "name": "list_files", "content": "[]"},
]


def test_openai_format_conversion():
    msgs = [DeepSeekProvider._to_openai(m) for m in HISTORY]
    assert msgs[1]["tool_calls"][0]["function"] == {"name": "read_file", "arguments": '{"path": "a.sql"}'}
    assert msgs[2] == {"role": "tool", "tool_call_id": "t1", "content": "SELECT 1"}


def test_anthropic_format_groups_tool_results_in_one_user_message():
    msgs = AnthropicProvider._to_anthropic(HISTORY)
    assert [m["role"] for m in msgs] == ["user", "assistant", "user"]
    assert [b["type"] for b in msgs[1]["content"]] == ["text", "tool_use", "tool_use"]
    assert [b["tool_use_id"] for b in msgs[2]["content"]] == ["t1", "t2"]
