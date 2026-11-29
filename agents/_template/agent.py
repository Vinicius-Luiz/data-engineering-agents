"""TEMPLATE de agente. Copie esta pasta, renomeie e preencha os TODOs.

    Copy-Item -Recurse agents/_template agents/meu_agente

Estrutura mínima de um agente no modo workflow (o recomendado para começar):
    1. descobrir os arquivos de entrada
    2. rodar checagens determinísticas (opcional, mas recomendado)
    3. uma chamada ao LLM por arquivo
    4. validar o JSON e devolver um Report
Para o modo agente (com ferramentas), veja como agents/sql_reviewer/agent.py usa core.loop.run_agent.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from core.config import load_config
from core.llm import LLMError, LLMProvider, get_provider
from core.output import Finding, Report, dedupe
from core.structured import StructuredOutputError, extract_json

AGENT_NAME = "Meu Agente"  # TODO
HERE = Path(__file__).parent
FILE_GLOB = "**/*.py"  # TODO: que arquivos este agente revisa?


def deterministic_checks(text: str, file: str) -> list[Finding]:
    """TODO: o que for objetivo, resolva aqui (sem LLM)."""
    return []


def parse_findings(text: str, file: str, max_line: int) -> list[Finding]:
    try:
        data = extract_json(text)
    except StructuredOutputError:
        return []
    out = []
    for item in data.get("findings", []) if isinstance(data, dict) else []:
        if isinstance(item, dict) and item.get("message"):
            out.append(
                Finding(
                    file=file,
                    line=min(max(int(item.get("line", 1) or 1), 1), max_line),
                    severity=str(item.get("severity", "info")),
                    rule=f"LLM-{item.get('category', 'general')}",
                    category=str(item.get("category", "general")),
                    message=str(item["message"]),
                    suggestion=str(item.get("suggestion", "")),
                    source="llm",
                )
            )
    return out


def review(paths: list[Path], provider: LLMProvider | None = None, cli: dict[str, Any] | None = None) -> Report:
    settings = load_config(HERE / "config.yaml", None, cli)
    system = (HERE / "prompt.md").read_text(encoding="utf-8")
    provider = provider or get_provider(settings.get("provider"), settings.get("model"))
    report = Report(agent=AGENT_NAME)

    files = [f for p in paths for f in ([p] if p.is_file() else sorted(p.glob(FILE_GLOB)))]
    for f in files[: settings["limits"]["max_files"]]:
        text = f.read_text(encoding="utf-8-sig", errors="replace")
        name = f.as_posix()
        report.files_reviewed.append(name)
        report.findings += deterministic_checks(text, name)
        numbered = "\n".join(f"{i:>4} | {line}" for i, line in enumerate(text.splitlines(), 1))
        try:
            resp = provider.chat(system, [{"role": "user", "content": f"Revise `{name}`:\n\n{numbered}"}])
        except LLMError as e:
            report.notes.append(f"{name}: {e}")
            continue
        report.findings += parse_findings(resp.text, name, len(text.splitlines()) or 1)

    report.findings = dedupe(report.findings)
    return report
