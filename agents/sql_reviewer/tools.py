"""Ferramentas específicas do SQL reviewer (usadas só no modo `agent`).

Somadas às ferramentas genéricas de arquivo do `core`, elas permitem ao modelo
investigar o contexto antes de opinar: "esta query junta `orders` com `customers`;
deixa eu abrir a definição de `customers` para ver se a chave é única".
"""

from __future__ import annotations

from pathlib import Path

from sqlglot import exp

from agents.sql_reviewer.rules import parse_sql, run_rules
from core.tools import Tool
from core.tools.files import make_file_tools, resolve_inside


def describe_sql(sql: str, dialect: str | None) -> dict:
    """Resumo estrutural de um SQL: tabelas, CTEs, joins, agregações."""
    result = parse_sql(sql, dialect)
    out = []
    for st in result.statements:
        e = st.expression
        ctes = [c.alias for c in e.find_all(exp.CTE)]
        tables = sorted({t.sql() for t in e.find_all(exp.Table) if t.name and t.name not in ctes})
        joins = []
        for j in e.find_all(exp.Join):
            on = j.args.get("on")
            using = j.args.get("using")
            joins.append(
                {
                    "type": " ".join(x for x in (j.args.get("side"), j.args.get("kind")) if x) or "INNER",
                    "table": j.this.sql(),
                    "condition": on.sql() if on is not None else (f"USING ({', '.join(u.sql() for u in using)})" if using else None),
                }
            )
        out.append(
            {
                "statement_type": type(e).__name__,
                "start_line": st.start_line,
                "tables": tables,
                "ctes": ctes,
                "joins": joins,
                "group_by": [g.sql() for s in e.find_all(exp.Select) if s.args.get("group") for g in s.args["group"].expressions],
                "aggregations": sorted({a.sql() for a in e.find_all(exp.AggFunc)})[:30],
                "has_window_functions": e.find(exp.Window) is not None,
            }
        )
    return {"statements": out, "parse_errors": [{"line": ln, "error": m} for ln, m in result.errors]}


def make_sql_tools(root: Path, dialect: str | None) -> list[Tool]:
    root = Path(root)

    def analyze_sql_file(path: str) -> dict:
        target = resolve_inside(root, path)
        return describe_sql(target.read_text(encoding="utf-8-sig", errors="replace"), dialect)

    def find_table_definition(table: str) -> list[dict]:
        """Procura arquivos que criam (CREATE ... table) ou que se chamam como a tabela."""
        name = table.split(".")[-1].strip('"`[]').lower()
        hits = []
        for p in sorted(root.resolve().rglob("*.sql")):
            if any(part in {".git", ".venv", "node_modules"} for part in p.parts):
                continue
            rel = str(p.relative_to(root.resolve())).replace("\\", "/")
            if p.stem.lower() == name:
                hits.append({"path": rel, "reason": "nome do arquivo"})
                continue
            try:
                text = p.read_text(encoding="utf-8-sig", errors="replace").lower()
            except OSError:
                continue
            for kw in ("table", "view"):
                if f"create {kw} {name}" in text or f"create or replace {kw} {name}" in text or f"{kw} if not exists {name}" in text:
                    hits.append({"path": rel, "reason": f"CREATE {kw.upper()}"})
                    break
        return hits[:10]

    def run_static_rules(path: str) -> list[dict]:
        target = resolve_inside(root, path)
        findings, notes = run_rules(target.read_text(encoding="utf-8-sig", errors="replace"), path, dialect)
        return [{"line": f.line, "rule": f.rule, "severity": f.severity, "message": f.message} for f in findings] + [
            {"note": n} for n in notes
        ]

    return make_file_tools(root) + [
        Tool(
            name="analyze_sql_file",
            description="Devolve a estrutura de um arquivo SQL: tabelas lidas, CTEs, joins com suas condições, "
            "GROUP BY e agregações. Mais barato que ler o arquivo inteiro quando você só precisa da estrutura.",
            parameters={
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
                "additionalProperties": False,
            },
            func=analyze_sql_file,
        ),
        Tool(
            name="find_table_definition",
            description="Procura no projeto o arquivo que define uma tabela/view (CREATE TABLE/VIEW ou arquivo "
            "com o mesmo nome). Use para checar granularidade e chaves antes de afirmar que um join duplica linhas.",
            parameters={
                "type": "object",
                "properties": {"table": {"type": "string", "description": "Nome da tabela, com ou sem schema."}},
                "required": ["table"],
                "additionalProperties": False,
            },
            func=find_table_definition,
        ),
        Tool(
            name="run_static_rules",
            description="Roda as regras determinísticas (SR001-SR007) num arquivo e devolve os achados.",
            parameters={
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
                "additionalProperties": False,
            },
            func=run_static_rules,
        ),
    ]
