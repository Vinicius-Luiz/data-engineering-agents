"""Linha de comando do SQL reviewer.

Exemplos:
    sql-reviewer review queries/                       # pasta inteira, provedor automático
    sql-reviewer review a.sql b.sql --dialect bigquery
    sql-reviewer review queries/ --mode agent -v       # vê o loop do agente acontecendo
    sql-reviewer review queries/ --no-llm              # só regras: grátis, sem chave
    sql-reviewer review queries/ --format markdown -o review.md
    sql-reviewer rules                                 # lista as regras determinísticas
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from dotenv import load_dotenv

from core.config import ConfigError
from core.llm import LLMError
from core.loop import Step
from core.output import RENDERERS, SEVERITIES, print_terminal


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="sql-reviewer", description="Revisor de SQL com regras + LLM.")
    sub = p.add_subparsers(dest="command", required=True)

    r = sub.add_parser("review", help="revisa arquivos ou pastas .sql")
    r.add_argument("paths", nargs="+", type=Path, help="arquivos .sql ou pastas")
    r.add_argument("--dialect", "-d", help="dialeto SQL (snowflake, bigquery, postgres, tsql...)")
    r.add_argument("--mode", "-m", choices=["workflow", "agent"], help="workflow (padrão) ou agent")
    r.add_argument("--provider", "-p", choices=["auto", "deepseek", "anthropic"], help="provedor de LLM")
    r.add_argument("--model", help="modelo (padrão do provedor se omitido)")
    r.add_argument("--format", "-f", choices=["terminal", *RENDERERS], default="terminal")
    r.add_argument("--output", "-o", type=Path, help="grava o relatório num arquivo")
    r.add_argument("--min-severity", choices=SEVERITIES, help="esconde achados abaixo disto")
    r.add_argument("--fail-on", choices=[*SEVERITIES, "never"], help="exit 1 se houver achado >= isto")
    r.add_argument("--no-llm", action="store_true", help="só regras determinísticas (sem custo)")
    r.add_argument("--config", type=Path, help="YAML de configuração (padrão: ./.sql-reviewer.yaml)")
    r.add_argument("--verbose", "-v", action="store_true", help="mostra cada passo do agente")

    sub.add_parser("rules", help="lista as regras determinísticas")
    sub.add_parser("dialects", help="lista os dialetos suportados pelo parser")
    return p


def main(argv: list[str] | None = None) -> int:
    load_dotenv()  # lê DEEPSEEK_API_KEY / ANTHROPIC_API_KEY do .env, se existir
    # Terminais Windows antigos não são UTF-8 por padrão; evita erro ao imprimir acentos/emoji.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)

    if args.command == "rules":
        from agents.sql_reviewer.rules import RULE_IDS, RULES

        for rule in RULES:
            doc = (rule.__doc__ or "").strip().splitlines()[0]
            print(doc)
        print(f"\n{len(RULE_IDS)} regras. Desligue com rules.disabled no YAML.")
        return 0
    if args.command == "dialects":
        from agents.sql_reviewer.rules import SUPPORTED_DIALECTS

        print(", ".join(SUPPORTED_DIALECTS))
        return 0

    from agents.sql_reviewer.agent import load_settings, review

    try:
        settings = load_settings(
            args.config,
            dialect=args.dialect,
            mode=args.mode,
            provider=args.provider,
            model=args.model,
            min_severity=args.min_severity,
            fail_on=args.fail_on,
            llm={"enabled": False} if args.no_llm else None,
        )
    except ConfigError as e:
        print(f"Erro de configuração: {e}", file=sys.stderr)
        return 2

    from rich.console import Console

    err = Console(stderr=True)

    def on_file(name: str) -> None:
        err.print(f"[dim]revisando {name}...[/dim]")

    def on_step(file: str, step: Step) -> None:
        if not args.verbose:
            return
        color = {"model": "magenta", "tool": "green", "limit": "red"}[step.kind]
        tokens = f" [dim]({step.data['tokens']} tokens)[/dim]" if step.data.get("tokens") else ""
        err.print(f"  [{color}]{step.kind:>5}[/] {step.detail}{tokens}")
        if step.kind == "tool" and step.data.get("error"):
            err.print(f"        [red]{step.data['result'][:200]}[/red]")

    try:
        report = review(args.paths, settings, on_step=on_step, on_file=on_file)
    except (LLMError, FileNotFoundError) as e:
        print(f"Erro: {e}", file=sys.stderr)
        return 2

    min_sev = settings.get("min_severity", "info")
    if args.format == "terminal" and not args.output:
        print_terminal(report, min_sev)
    else:
        text = RENDERERS["markdown" if args.format == "terminal" else args.format](report, min_sev)
        if args.output:
            args.output.write_text(text, encoding="utf-8")
            err.print(f"relatório salvo em {args.output}")
        else:
            print(text)

    fail_on = settings.get("fail_on", "error")
    return 1 if fail_on != "never" and report.has_at_least(fail_on) else 0


if __name__ == "__main__":
    sys.exit(main())
