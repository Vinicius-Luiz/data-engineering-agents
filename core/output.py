"""Saída padronizada, igual para todos os agentes.

Todo agente produz uma lista de `Finding` (achados). Este módulo filtra pela
severidade mínima, remove duplicatas e renderiza em vários formatos:

- `terminal`: tabela colorida (uso local)
- `markdown`: para colar num PR, issue ou no job summary do GitHub
- `json`: para outras ferramentas consumirem (e para os evals)
- `github`: annotations (`::warning file=...`) que aparecem inline no PR
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any

SEVERITIES = ("info", "warning", "error")
SEVERITY_RANK = {s: i for i, s in enumerate(SEVERITIES)}
ICONS = {"info": "🔵", "warning": "🟡", "error": "🔴"}


@dataclass
class Finding:
    file: str
    line: int
    severity: str  # info | warning | error
    rule: str  # ex.: SR001 (regra determinística) ou LLM-cardinality (achado do modelo)
    category: str  # performance | correctness | cardinality | null-handling | security | readability | maintainability
    message: str
    suggestion: str = ""
    source: str = "rule"  # "rule" (determinístico) | "llm"
    confidence: float = 1.0

    def __post_init__(self) -> None:
        if self.severity not in SEVERITY_RANK:
            self.severity = "info"
        self.line = max(int(self.line or 1), 1)


@dataclass
class Report:
    agent: str
    findings: list[Finding] = field(default_factory=list)
    files_reviewed: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)  # avisos sobre a execução (ex.: arquivo não parseado)
    meta: dict[str, Any] = field(default_factory=dict)  # provedor, modelo, tokens, modo...

    def filtered(self, min_severity: str = "info") -> list[Finding]:
        floor = SEVERITY_RANK[min_severity]
        items = [f for f in self.findings if SEVERITY_RANK[f.severity] >= floor]
        return sorted(items, key=lambda f: (f.file, f.line, -SEVERITY_RANK[f.severity]))

    def counts(self, min_severity: str = "info") -> dict[str, int]:
        c = {s: 0 for s in SEVERITIES}
        for f in self.filtered(min_severity):
            c[f.severity] += 1
        return c

    def has_at_least(self, severity: str) -> bool:
        return any(SEVERITY_RANK[f.severity] >= SEVERITY_RANK[severity] for f in self.findings)


def dedupe(findings: list[Finding], line_window: int = 2) -> list[Finding]:
    """Remove achados repetidos.

    - Mesma regra na mesma linha: duplicata exata.
    - Regra determinística e LLM apontando a mesma categoria em linhas próximas:
      o LLM provavelmente repetiu o que a regra já disse.
    Mantém o de maior severidade; em empate, o determinístico (mais confiável).
    """
    ordered = sorted(findings, key=lambda f: (-SEVERITY_RANK[f.severity], f.source != "rule"))
    kept: list[Finding] = []
    for f in ordered:
        dup = any(
            k.file == f.file
            and (
                (k.rule == f.rule and k.line == f.line)
                or (k.source != f.source and k.category == f.category and abs(k.line - f.line) <= line_window)
            )
            for k in kept
        )
        if not dup:
            kept.append(f)
    return kept


# ---------------------------------------------------------------------------
# Renderizadores
# ---------------------------------------------------------------------------


def to_json(report: Report, min_severity: str = "info") -> str:
    return json.dumps(
        {
            "agent": report.agent,
            "summary": report.counts(min_severity),
            "files_reviewed": report.files_reviewed,
            "findings": [asdict(f) for f in report.filtered(min_severity)],
            "notes": report.notes,
            "meta": report.meta,
        },
        ensure_ascii=False,
        indent=2,
    )


def to_markdown(report: Report, min_severity: str = "info") -> str:
    items = report.filtered(min_severity)
    c = report.counts(min_severity)
    lines = [
        f"## {report.agent}",
        "",
        f"**{len(report.files_reviewed)}** arquivo(s) revisado(s) · "
        f"{ICONS['error']} {c['error']} erro(s) · {ICONS['warning']} {c['warning']} aviso(s) · {ICONS['info']} {c['info']} info",
        "",
    ]
    if not items:
        lines.append("Nenhum problema encontrado acima do limite de severidade. ✅")
    for f in items:
        origin = "regra" if f.source == "rule" else "LLM"
        lines.append(f"### {ICONS[f.severity]} `{f.file}:{f.line}` · {f.rule} · {f.category} ({origin})")
        lines.append("")
        lines.append(f.message)
        if f.suggestion:
            lines += ["", f"**Sugestão:** {f.suggestion}"]
        lines.append("")
    if report.notes:
        lines += ["---", "", "**Notas da execução**", ""] + [f"- {n}" for n in report.notes]
    if report.meta:
        lines += ["", "<sub>" + " · ".join(f"{k}: {v}" for k, v in report.meta.items()) + "</sub>"]
    return "\n".join(lines).rstrip() + "\n"


def to_github_annotations(report: Report, min_severity: str = "info") -> str:
    level = {"info": "notice", "warning": "warning", "error": "error"}
    out = []
    for f in report.filtered(min_severity):
        msg = f.message + (f" Sugestão: {f.suggestion}" if f.suggestion else "")
        msg = msg.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        out.append(f"::{level[f.severity]} file={f.file},line={f.line},title={f.rule} ({f.category})::{msg}")
    return "\n".join(out)


def print_terminal(report: Report, min_severity: str = "info") -> None:
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table

    console = Console()
    items = report.filtered(min_severity)
    colors = {"info": "cyan", "warning": "yellow", "error": "red"}

    if not items:
        console.print(Panel("Nenhum problema encontrado acima do limite de severidade. ✅", title=report.agent))
    else:
        table = Table(title=report.agent, show_lines=True, expand=True)
        table.add_column("Local", style="bold", overflow="fold", ratio=1, min_width=14)
        table.add_column("Sev.", no_wrap=True)
        table.add_column("Regra", no_wrap=True)
        table.add_column("Problema e sugestão", ratio=3, min_width=30)
        for f in items:
            body = f.message + (f"\n[dim]→ {f.suggestion}[/dim]" if f.suggestion else "")
            origin = "" if f.source == "rule" else " [magenta](LLM)[/magenta]"
            table.add_row(
                f"{f.file}:{f.line}", f"[{colors[f.severity]}]{f.severity}[/]", f"{f.rule}\n[dim]{f.category}[/dim]{origin}", body
            )
        console.print(table)

    c = report.counts(min_severity)
    console.print(
        f"[bold]{len(report.files_reviewed)}[/bold] arquivo(s) · [red]{c['error']} erro(s)[/red] · "
        f"[yellow]{c['warning']} aviso(s)[/yellow] · [cyan]{c['info']} info[/cyan]"
    )
    for n in report.notes:
        console.print(f"[dim]nota: {n}[/dim]")
    if report.meta:
        console.print("[dim]" + " · ".join(f"{k}: {v}" for k, v in report.meta.items()) + "[/dim]")


RENDERERS = {"json": to_json, "markdown": to_markdown, "github": to_github_annotations}
