"""Roda os evals do SQL reviewer e imprime um placar.

    python -m agents.sql_reviewer.evals.run_evals                 # regras + LLM (precisa de chave)
    python -m agents.sql_reviewer.evals.run_evals --no-llm        # só regras (offline)
    python -m agents.sql_reviewer.evals.run_evals --mode agent
    python -m agents.sql_reviewer.evals.run_evals --case 02 --show

Métricas:
- recall: dos achados esperados, quantos o agente encontrou.
- falsos positivos: achados >= warning em queries que deveriam estar limpas.
Rode antes e depois de mudar o prompt.md: se o recall cair ou os falsos
positivos subirem, a mudança piorou o agente.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

from agents.sql_reviewer.agent import load_settings, review
from core.output import SEVERITY_RANK, Finding

HERE = Path(__file__).parent


def matches(exp_item: dict[str, Any], f: Finding) -> bool:
    if "rule" in exp_item and f.rule != exp_item["rule"]:
        return False
    if "category" in exp_item:
        cats = exp_item["category"] if isinstance(exp_item["category"], list) else [exp_item["category"]]
        if f.category not in cats:
            return False
    if "lines" in exp_item:
        lo, hi = exp_item["lines"]
        if not lo <= f.line <= hi:
            return False
    if "min_severity" in exp_item and SEVERITY_RANK[f.severity] < SEVERITY_RANK[exp_item["min_severity"]]:
        return False
    return True


def score_case(case: dict[str, Any], findings: list[Finding], mode: str) -> dict[str, Any]:
    required = [e for e in case.get("expect", []) if mode in e.get("modes", [mode])]
    used: set[int] = set()
    missed = []
    for e in required:
        idx = next((i for i, f in enumerate(findings) if i not in used and matches(e, f)), None)
        if idx is None:
            missed.append(e)
        else:
            used.add(idx)
    noise_floor = SEVERITY_RANK[case.get("noise_floor", "warning")]
    false_pos = [f for f in findings if case.get("expect_none") and SEVERITY_RANK[f.severity] >= noise_floor]
    return {
        "expected": len(required),
        "found": len(required) - len(missed),
        "missed": missed,
        "false_positives": false_pos,
        "extras": [f for i, f in enumerate(findings) if i not in used and f not in false_pos],
    }


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["workflow", "agent"], default="workflow")
    ap.add_argument("--provider", default=None)
    ap.add_argument("--model", default=None)
    ap.add_argument("--no-llm", action="store_true")
    ap.add_argument("--case", help="roda só os casos cujo arquivo começa com isto")
    ap.add_argument("--show", action="store_true", help="mostra todos os achados de cada caso")
    ap.add_argument("--json", type=Path, help="grava o resultado detalhado em JSON")
    args = ap.parse_args(argv)

    spec = yaml.safe_load((HERE / "expected.yaml").read_text(encoding="utf-8"))
    cases = [c for c in spec["cases"] if not args.case or c["file"].startswith(args.case)]
    if args.no_llm:
        # Sem LLM, só faz sentido cobrar o que as regras conseguem achar.
        cases = [
            {**c, "expect": [e for e in c.get("expect", []) if "rule" in e]}
            for c in cases
        ]

    totals = {"expected": 0, "found": 0, "fp": 0, "tokens": 0}
    rows, detail = [], []
    started = time.time()
    for case in cases:
        settings = load_settings(
            None,
            dialect=case.get("dialect"),
            mode=args.mode,
            provider=args.provider,
            model=args.model,
            llm={"enabled": False} if args.no_llm else None,
        )
        report = review([HERE / "fixtures" / case["file"]], settings)
        result = score_case(case, report.findings, args.mode)
        totals["expected"] += result["expected"]
        totals["found"] += result["found"]
        totals["fp"] += len(result["false_positives"])
        totals["tokens"] += int(report.meta.get("tokens", 0))
        ok = not result["missed"] and not result["false_positives"]
        rows.append((case["file"], result, ok))
        detail.append(
            {
                "file": case["file"],
                "ok": ok,
                **{k: v for k, v in result.items() if k in ("expected", "found", "missed")},
                "false_positives": [asdict(f) for f in result["false_positives"]],
                "findings": [asdict(f) for f in report.findings],
                "notes": report.notes,
            }
        )
        status = "PASS" if ok else "FAIL"
        print(f"{status}  {case['file']:<36} esperado {result['found']}/{result['expected']}  "
              f"falsos+ {len(result['false_positives'])}  extras {len(result['extras'])}")
        for m in result["missed"]:
            print(f"        faltou: {m}")
        for f in result["false_positives"]:
            print(f"        falso positivo: linha {f.line} {f.rule} {f.severity}: {f.message[:110]}")
        if args.show:
            for f in report.findings:
                print(f"        · L{f.line} {f.severity:<7} {f.rule:<18} {f.message[:120]}")
        for n in report.notes:
            if "falha" in n or "ignorada" in n:
                print(f"        nota: {n}")

    recall = totals["found"] / totals["expected"] if totals["expected"] else 1.0
    passed = sum(1 for *_, ok in rows if ok)
    print("-" * 80)
    print(f"modo={args.mode} llm={'não' if args.no_llm else 'sim'}  casos {passed}/{len(rows)}  "
          f"recall {recall:.0%} ({totals['found']}/{totals['expected']})  falsos positivos {totals['fp']}  "
          f"tokens {totals['tokens']}  tempo {time.time() - started:.0f}s")
    if args.json:
        args.json.write_text(json.dumps({"totals": totals, "recall": recall, "cases": detail}, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if passed == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
