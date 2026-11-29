"""Garante que o template continua funcionando como ponto de partida."""

from agents._template.agent import review
from core.llm import FakeProvider, LLMResponse


def test_template_review_runs_with_fake_provider(tmp_path):
    (tmp_path / "dag.py").write_text("a = 1\nb = 2\n")
    fake = FakeProvider([LLMResponse('{"findings": [{"line": 2, "severity": "warning", "category": "x", "message": "m"}]}')])
    report = review([tmp_path], provider=fake)
    assert [(f.line, f.severity) for f in report.findings] == [(2, "warning")]
    assert "   2 | b = 2" in fake.calls[0]["messages"][0]["content"]
