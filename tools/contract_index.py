"""Gera contracts/INDEX.md: uma linha por contrato, para o agente achar a tabela sem abrir todos os contratos.

O índice é derivado dos contratos (nunca editado à mão). O CI roda com --check e falha se ele estiver desatualizado.

Uso:
  python tools/contract_index.py           # regrava contracts/INDEX.md
  python tools/contract_index.py --check   # sai 1 se o arquivo não bate com os contratos
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONTRACTS = ROOT / "contracts"
INDEX = CONTRACTS / "INDEX.md"


def cell(text: str) -> str:
    return " ".join(str(text or "").split()).replace("|", "\\|")


def render(root: Path = CONTRACTS) -> str:
    gold, source = [], []
    for path in sorted(root.glob("*/gold/*.odcs.yaml"), key=lambda p: (p.parent.parent.name.lower(), p.stem)):
        c = yaml.safe_load(path.read_text(encoding="utf-8"))
        obj = c["schema"][0]
        gold.append(f"| `{obj['name']}` | {path.parent.parent.name} | {cell(obj.get('description'))} | {c['status']} "
                    f"| [contrato]({path.relative_to(root).as_posix()}) |")
    for path in sorted(root.glob("*/contract.odcs.yaml"), key=lambda p: p.parent.name.lower()):
        c = yaml.safe_load(path.read_text(encoding="utf-8"))
        tables = ", ".join(o["name"] for o in c.get("schema") or [])
        source.append(f"| {path.parent.name} | {tables} | {c['status']} "
                      f"| [contrato]({path.relative_to(root).as_posix()}) |")
    return "\n".join([
        "# Índice dos contratos",
        "",
        "Gerado por `tools/contract_index.py`, não edite. Para responder sobre os dados, ache aqui a tabela do ouro e abra só o contrato dela.",
        "",
        "## Ouro (consumo): um contrato por tabela",
        "",
        "| Tabela | Banco | O que tem | Status | Contrato |",
        "|---|---|---|---|---|",
        *gold,
        "",
        "## Origem, bronze e prata: um contrato por banco",
        "",
        "Entrada dos jobs do lake. Consulte só quando o ouro não responde.",
        "",
        "| Banco | Tabelas | Status | Contrato |",
        "|---|---|---|---|",
        *source,
        "",
    ])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Gera o índice dos contratos (contracts/INDEX.md).")
    parser.add_argument("--check", action="store_true", help="só confere; sai 1 se o índice estiver desatualizado")
    args = parser.parse_args(argv)
    text = render()
    if args.check:
        if not INDEX.exists() or INDEX.read_text(encoding="utf-8") != text:
            print("contracts/INDEX.md desatualizado: rode python tools/contract_index.py", file=sys.stderr)
            return 1
        return 0
    INDEX.write_text(text, encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
