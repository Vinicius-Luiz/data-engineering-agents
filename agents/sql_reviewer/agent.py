"""SQL reviewer: o agente propriamente dito.

Fluxo (modo `workflow`, o padrão):

    arquivos .sql
        │
        ▼
    [1] regras determinísticas (sqlglot)  ──► achados "rule"
        │
        ▼
    [2] 1 chamada ao LLM por arquivo, com o SQL numerado + os achados das regras
        │                                    ──► achados "llm"
        ▼
    [3] validação + filtro de confiança + deduplicação
        │
        ▼
    Report (terminal / markdown / json / github)

No modo `agent`, o passo [2] vira o loop de `core.loop.run_agent`: o modelo
recebe ferramentas (ler arquivos, achar a definição de uma tabela, analisar
estrutura) e decide sozinho o que investigar antes de responder.
"""

from __future__ import annotations

import fnmatch
from pathlib import Path
from typing import Any, Callable

from agents.sql_reviewer.rules import run_rules
from agents.sql_reviewer.tools import make_sql_tools
from core.config import load_config
from core.llm import LLMError, LLMProvider, Usage, get_provider
from core.loop import Step, run_agent
from core.output import Finding, Report, dedupe
from core.structured import StructuredOutputError, extract_json
from core.tools import ToolRegistry

AGENT_NAME = "SQL Reviewer"
HERE = Path(__file__).parent
CATEGORIES = {"correctness", "cardinality", "null-handling", "performance", "security", "readability", "maintainability"}

AGENT_MODE_ADDENDUM = """
## Modo investigação (você tem ferramentas)

Você pode chamar ferramentas para ler outros arquivos SQL do projeto antes de concluir.
Use-as quando um achado depende de contexto que não está no arquivo, por exemplo para
confirmar se uma chave de join é única na tabela de origem (`find_table_definition` e depois
`read_file` ou `analyze_sql_file`). Não investigue por investigar: no máximo poucas chamadas,
e só quando mudam a sua conclusão. Quando terminar, responda só com o JSON final.
"""


def load_prompt(dialect: str | None, mode: str) -> str:
    prompt = (HERE / "prompt.md").read_text(encoding="utf-8").replace("{dialect}", dialect or "genérico (ANSI)")
    return prompt + (AGENT_MODE_ADDENDUM if mode == "agent" else "")


def load_settings(config_path: Path | None = None, **cli: Any) -> dict[str, Any]:
    user = config_path or (Path.cwd() / ".sql-reviewer.yaml")
    return load_config(HERE / "config.yaml", user, cli)


# ---------------------------------------------------------------------------
# Descoberta de arquivos
# ---------------------------------------------------------------------------


def collect_files(paths: list[Path], include: list[str], exclude: list[str]) -> list[tuple[Path, Path]]:
    """Devolve (arquivo, raiz) para cada .sql. A raiz delimita o que o agente pode ler."""
    found: list[tuple[Path, Path]] = []
    for p in paths:
        p = p.resolve()
        if p.is_file():
            found.append((p, p.parent))
            continue
        if not p.is_dir():
            raise FileNotFoundError(f"Caminho não encontrado: {p}")
        for f in sorted(p.rglob("*")):
            if not f.is_file():
                continue
            rel = f.relative_to(p).as_posix()
            if any(glob_match(rel, pat) for pat in include) and not any(glob_match(rel, pat) for pat in exclude):
                found.append((f, p))
    return found


def glob_match(rel: str, pattern: str) -> bool:
    """fnmatch com `**/` opcional: `**/*.sql` casa `a.sql` e `x/y/a.sql`."""
    if fnmatch.fnmatch(rel, pattern):
        return True
    return pattern.startswith("**/") and glob_match(rel, pattern[3:])


def display_path(f: Path) -> str:
    try:
        return f.relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return f.as_posix()


# ---------------------------------------------------------------------------
# Passo LLM
# ---------------------------------------------------------------------------


def numbered(sql: str) -> str:
    return "\n".join(f"{i:>4} | {line}" for i, line in enumerate(sql.splitlines(), start=1))


def build_task(file: str, sql: str, rule_findings: list[Finding], notes: list[str]) -> str:
    already = "\n".join(f"- linha {f.line}: {f.rule} {f.message}" for f in rule_findings) or "- (nenhum)"
    extra = ("\n\nNotas do parser:\n" + "\n".join(f"- {n}" for n in notes)) if notes else ""
    return (
        f"Revise o arquivo `{file}`.\n\n"
        f"Achados que as regras determinísticas já registraram (não repita):\n{already}{extra}\n\n"
        f"<sql_file path=\"{file}\">\n{numbered(sql)}\n</sql_file>"
    )


def parse_llm_findings(text: str, file: str, max_line: int, min_confidence: float) -> tuple[list[Finding], list[str]]:
    """Converte o JSON do modelo em `Finding`s, descartando o que for inválido."""
    notes: list[str] = []
    try:
        data = extract_json(text)
    except StructuredOutputError as e:
        return [], [f"{file}: resposta do LLM ignorada ({e})"]

    raw = data.get("findings", []) if isinstance(data, dict) else data if isinstance(data, list) else []
    out = []
    for item in raw:
        if not isinstance(item, dict) or not item.get("message"):
            continue
        try:
            confidence = float(item.get("confidence", 0.7))
        except (TypeError, ValueError):
            confidence = 0.7
        if confidence < min_confidence:
            continue
        category = str(item.get("category", "correctness")).lower()
        if category not in CATEGORIES:
            category = "correctness"
        try:
            line = int(item.get("line", 1))
        except (TypeError, ValueError):
            line = 1
        out.append(
            Finding(
                file=file,  # nunca confie no caminho que o modelo devolve
                line=min(max(line, 1), max(max_line, 1)),
                severity=str(item.get("severity", "info")).lower(),
                rule=f"LLM-{category}",
                category=category,
                message=str(item["message"]).strip(),
                suggestion=str(item.get("suggestion", "")).strip(),
                source="llm",
                confidence=round(confidence, 2),
            )
        )
    return out, notes


# ---------------------------------------------------------------------------
# Orquestração
# ---------------------------------------------------------------------------


def review(
    paths: list[Path],
    settings: dict[str, Any],
    provider: LLMProvider | None = None,
    on_step: Callable[[str, Step], None] | None = None,
    on_file: Callable[[str], None] | None = None,
) -> Report:
    """Revisa os arquivos e devolve um `Report`. É a função que CLI, Action e evals chamam."""
    dialect = settings.get("dialect")
    mode = settings.get("mode", "workflow")
    limits = settings.get("limits", {})
    use_rules = settings.get("rules", {}).get("enabled", True)
    use_llm = settings.get("llm", {}).get("enabled", True)
    disabled = set(settings.get("rules", {}).get("disabled", []))
    min_conf = float(settings.get("min_confidence", 0.5))

    report = Report(agent=AGENT_NAME)
    files = collect_files(paths, settings.get("include", ["**/*.sql"]), settings.get("exclude", []))
    max_files = limits.get("max_files", 50)
    if len(files) > max_files:
        report.notes.append(f"{len(files)} arquivos encontrados; revisando só os {max_files} primeiros (limits.max_files).")
        files = files[:max_files]

    if use_llm and provider is None:
        provider = get_provider(settings.get("provider"), settings.get("model"))
    system = load_prompt(dialect, mode) if use_llm else ""
    usage = Usage()
    findings: list[Finding] = []

    for path, root in files:
        name = display_path(path)
        if on_file:
            on_file(name)
        sql = path.read_text(encoding="utf-8-sig", errors="replace")
        report.files_reviewed.append(name)
        if not sql.strip():
            continue

        rule_findings, notes = run_rules(sql, name, dialect, disabled) if use_rules else ([], [])
        findings += rule_findings
        report.notes += notes

        if not use_llm:
            continue
        if len(sql) > limits.get("max_file_chars", 60_000):
            report.notes.append(f"{name}: arquivo grande demais para o LLM (limits.max_file_chars); só regras.")
            continue

        task = build_task(name, sql, rule_findings, notes)
        try:
            if mode == "agent":
                tools = ToolRegistry(make_sql_tools(root, dialect))
                result = run_agent(
                    provider,
                    system,
                    task,
                    tools,
                    max_iterations=limits.get("max_iterations", 8),
                    max_total_tokens=limits.get("max_total_tokens", 150_000),
                    max_tokens_per_call=settings.get("llm", {}).get("max_tokens_per_call", 8000),
                    on_step=(lambda s, n=name: on_step(n, s)) if on_step else None,
                )
                text, call_usage = result.text, result.usage
                if result.stopped_by_limit:
                    report.notes.append(f"{name}: o agente atingiu o limite de iterações/tokens.")
            else:
                resp = provider.chat(system, [{"role": "user", "content": task}], max_tokens=settings.get("llm", {}).get("max_tokens_per_call", 8000))
                text, call_usage = resp.text, resp.usage
                if resp.stop_reason == "refusal":
                    report.notes.append(f"{name}: o modelo recusou revisar este arquivo.")
                if on_step:
                    on_step(name, Step("model", "chamada única (workflow)", {"tokens": resp.usage.total}))
        except LLMError as e:
            report.notes.append(f"{name}: falha no LLM, só regras aplicadas ({e}).")
            continue

        usage.add(call_usage)
        llm_findings, llm_notes = parse_llm_findings(text, name, len(sql.splitlines()), min_conf)
        findings += llm_findings
        report.notes += llm_notes

    report.findings = dedupe(findings)
    report.meta = {"modo": mode, "dialeto": dialect or "genérico"}
    if use_llm and provider is not None:
        report.meta.update({"provedor": provider.name, "modelo": provider.model, "tokens": usage.total})
    else:
        report.meta["llm"] = "desligado"
    return report
