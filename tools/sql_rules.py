"""Regras determinísticas de SQL (sqlglot). Sem LLM, sem rede, sem chave.

É a única lógica do SQL reviewer que vive em Python, porque é objetiva: o mesmo SQL
dá sempre o mesmo resultado. O julgamento (cardinalidade, intenção, NULLs...) fica
com o LLM da sessão, guiado pela skill `.claude/skills/sql-review/SKILL.md`.

Uso:
    python tools/sql_rules.py <arquivos ou pastas> [--dialect spark] [--format text|json]
    python tools/sql_rules.py --list-rules
    python tools/sql_rules.py --list-dialects

Exit code: 1 se houver achado `error`, 0 caso contrário, 2 em erro de uso.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Iterator

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError, TokenError
from sqlglot.tokens import TokenType

SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__"}


@dataclass
class Finding:
    file: str
    line: int
    severity: str  # info | warning | error
    rule: str
    category: str
    message: str
    suggestion: str


@dataclass
class Hit:
    node: exp.Expression
    rule: str
    severity: str
    category: str
    message: str
    suggestion: str


# ---------------------------------------------------------------------------
# Parsing: um statement por vez, com linhas absolutas no arquivo
# ---------------------------------------------------------------------------


def parse_sql(sql: str, dialect: str | None) -> tuple[list[tuple[exp.Expression, int]], list[tuple[int, str]]]:
    """Devolve ([(statement, linha_inicial)], [(linha, erro)]). Um statement ruim não bloqueia os outros."""
    try:
        tokens = sqlglot.tokenize(sql, read=dialect)
    except TokenError as e:
        return [], [(1, f"não foi possível tokenizar: {e}")]

    chunks: list[list] = [[]]
    for tok in tokens:
        if tok.token_type == TokenType.SEMICOLON:
            chunks.append([])
        else:
            chunks[-1].append(tok)

    statements, errors = [], []
    for chunk in filter(None, chunks):
        start_line = chunk[0].line
        line_start = sql.rfind("\n", 0, chunk[0].start) + 1
        text = sql[line_start : chunk[-1].end + 1]
        try:
            parsed = [e for e in sqlglot.parse(text, read=dialect) if e is not None]
        except (ParseError, TokenError) as e:
            errs = getattr(e, "errors", None)
            msg = f"{errs[0].get('description')} perto de '{errs[0].get('highlight')}'" if errs else str(e).splitlines()[0]
            errors.append((start_line, msg))
            continue
        for expression in parsed:
            for node in expression.walk():  # linhas relativas ao trecho → absolutas no arquivo
                meta = getattr(node, "_meta", None)
                if meta and "line" in meta:
                    meta["line"] += start_line - 1
            statements.append((expression, start_line))
    return statements, errors


def line_of(node: exp.Expression, default: int) -> int:
    for n in node.walk():
        meta = getattr(n, "_meta", None)
        if meta and "line" in meta:
            return meta["line"]
    return default


# ---------------------------------------------------------------------------
# Regras. Para criar uma: função que faz `yield Hit(...)` + registrar em RULES.
# ---------------------------------------------------------------------------


def rule_select_star(stmt: exp.Expression, dialect: str | None = None) -> Iterator[Hit]:
    """SR001: SELECT * / t.* fora de COUNT(*) e de EXISTS."""
    for star in stmt.find_all(exp.Star):
        parent = star.parent.parent if isinstance(star.parent, exp.Column) else star.parent
        if isinstance(parent, exp.Select) and not parent.find_ancestor(exp.Exists):
            yield Hit(star, "SR001", "warning", "maintainability",
                      "SELECT * traz todas as colunas: quebra quando a origem muda e, em bancos colunares, lê colunas que ninguém usa.",
                      "Liste explicitamente as colunas necessárias.")


def _where_links(select: exp.Select | None, join: exp.Join) -> bool:
    """O WHERE tem um predicado entre colunas que envolve a tabela deste join?

    Coluna sem qualificador (sem `t.`) torna a resposta incerta: nesse caso
    assume que liga, para não acusar produto cartesiano sem certeza.
    """
    where = select.args.get("where") if select is not None else None
    if where is None:
        return False
    target = join.this.alias_or_name.lower()
    for pred in where.find_all(*_COMPARISONS):
        cols = list(pred.find_all(exp.Column))
        if len({c.table.lower() for c in cols}) < 2 and all(c.table for c in cols):
            continue  # predicado de uma tabela só (ex.: filtro de data)
        if any(not c.table for c in cols) or target in {c.table.lower() for c in cols}:
            return True
    return False


def rule_join_without_condition(stmt: exp.Expression, dialect: str | None = None) -> Iterator[Hit]:
    """SR002: JOIN sem ON/USING (produto cartesiano acidental)."""
    # Agrupa por SELECT: várias tabelas soltas na mesma consulta são UM problema (um achado só).
    groups: dict[int, dict[str, list[exp.Join]]] = {}
    for join in stmt.find_all(exp.Join):
        if join.args.get("on") is not None or join.args.get("using"):
            continue
        if isinstance(join.this, (exp.Unnest, exp.Lateral)) or join.this.find(exp.Unnest):
            continue
        select = join.find_ancestor(exp.Select)
        if (join.args.get("kind") or "").upper() == "CROSS":
            yield Hit(join, "SR002", "info", "cardinality", "CROSS JOIN explícito: o resultado é o produto das duas tabelas.",
                      "Confirme que é intencional e que a tabela da direita é pequena.")
            continue
        kind = "implicito" if _where_links(select, join) else "cartesiano"
        groups.setdefault(id(select), {}).setdefault(kind, []).append(join)

    for by_kind in groups.values():
        if joins := by_kind.get("cartesiano"):
            names = ", ".join(f"`{j.this.alias_or_name}`" for j in joins)
            yield Hit(joins[0], "SR002", "error", "cardinality",
                      f"Produto cartesiano: {names} não {'têm' if len(joins) > 1 else 'tem'} condição de ligação com o resto "
                      f"da consulta (nem ON, nem predicado no WHERE).",
                      "Adicione JOIN ... ON <chave> = <chave> para cada tabela, ou CROSS JOIN se for intencional.")
        if joins := by_kind.get("implicito"):
            names = ", ".join(f"`{j.this.alias_or_name}`" for j in joins)
            yield Hit(joins[0], "SR002", "info", "readability",
                      f"Join implícito com {names}: a condição está no WHERE, onde é fácil esquecê-la ao editar.",
                      "Use JOIN ... ON <condição> explícito.")


def rule_dml_without_where(stmt: exp.Expression, dialect: str | None = None) -> Iterator[Hit]:
    """SR003: DELETE/UPDATE sem WHERE."""
    if isinstance(stmt, (exp.Delete, exp.Update)) and not stmt.args.get("where"):
        verb = "DELETE" if isinstance(stmt, exp.Delete) else "UPDATE"
        yield Hit(stmt, "SR003", "error", "correctness", f"{verb} sem WHERE afeta todas as linhas da tabela.",
                  "Adicione um WHERE; se a intenção é limpar tudo, use TRUNCATE de forma explícita.")


def rule_order_by_in_subquery(stmt: exp.Expression, dialect: str | None = None) -> Iterator[Hit]:
    """SR004: ORDER BY dentro de subquery/CTE sem LIMIT/TOP."""
    for select in stmt.find_all(exp.Select):
        if select is stmt or not select.args.get("order") or select.args.get("limit"):
            continue
        if select.find_ancestor(exp.Subquery, exp.CTE) is None or select.find_ancestor(exp.Window):
            continue
        yield Hit(select.args["order"], "SR004", "info", "performance",
                  "ORDER BY em subquery/CTE sem LIMIT: a ordem não é garantida no resultado final e o custo é desperdiçado.",
                  "Ordene só na query externa (ou adicione LIMIT, se for um top-N).")


_COMPARISONS = (exp.EQ, exp.NEQ, exp.GT, exp.GTE, exp.LT, exp.LTE)


def rule_function_on_filtered_column(stmt: exp.Expression, dialect: str | None = None) -> Iterator[Hit]:
    """SR005: função sobre coluna no WHERE (ex.: DATE(col) = '...') impede pruning/índices."""
    for where in stmt.find_all(exp.Where):
        for cmp in where.find_all(*_COMPARISONS):
            for side, other in ((cmp.left, cmp.right), (cmp.right, cmp.left)):
                if (isinstance(side, exp.Func) and not isinstance(side, (exp.AggFunc, exp.Coalesce))
                        and side.find(exp.Column) is not None and other.find(exp.Column) is None
                        and other.find(exp.Select) is None):
                    yield Hit(side, "SR005", "info", "performance",
                              f"Função aplicada à coluna no filtro (`{side.sql(dialect=dialect)}`): impede uso de índice/partição.",
                              "Reescreva como intervalo sobre a coluna crua (col >= x AND col < y).")
                    break


def rule_not_in_subquery(stmt: exp.Expression, dialect: str | None = None) -> Iterator[Hit]:
    """SR006: NOT IN (SELECT ...) retorna vazio se a subquery tiver algum NULL."""
    for not_ in stmt.find_all(exp.Not):
        if isinstance(not_.this, exp.In) and not_.this.args.get("query") is not None:
            yield Hit(not_, "SR006", "warning", "null-handling",
                      "NOT IN com subquery: um único NULL na subquery faz a query retornar zero linhas, sem erro.",
                      "Use NOT EXISTS ou filtre NULLs na subquery.")


def rule_leading_wildcard_like(stmt: exp.Expression, dialect: str | None = None) -> Iterator[Hit]:
    """SR007: LIKE '%...' não usa índice e força varredura completa."""
    for like in stmt.find_all(exp.Like, exp.ILike):
        p = like.expression
        if isinstance(p, exp.Literal) and p.is_string and p.this.startswith("%"):
            yield Hit(like, "SR007", "info", "performance", f"LIKE com curinga no início (`{p.sql(dialect=dialect)}`): varre a tabela toda.",
                      "Filtre por prefixo, ou use busca textual/coluna normalizada.")


RULES: list[Callable[..., Iterator[Hit]]] = [
    rule_select_star, rule_join_without_condition, rule_dml_without_where, rule_order_by_in_subquery,
    rule_function_on_filtered_column, rule_not_in_subquery, rule_leading_wildcard_like,
]


def check(sql: str, file: str, dialect: str | None, disabled: set[str] = frozenset()) -> tuple[list[Finding], list[str]]:
    """Roda todas as regras num SQL. Devolve (achados, notas sobre trechos não lidos)."""
    statements, errors = parse_sql(sql, dialect)
    notes = [f"{file}:{ln}: o parser não leu este trecho ({msg}); revise-o só por julgamento." for ln, msg in errors]
    findings = [
        Finding(file, line_of(h.node, start), h.severity, h.rule, h.category, h.message, h.suggestion)
        for stmt, start in statements for rule in RULES for h in rule(stmt, dialect) if h.rule not in disabled
    ]
    return sorted(findings, key=lambda f: (f.file, f.line, f.rule)), notes


def collect(paths: list[Path]) -> list[Path]:
    files = []
    for p in paths:
        if p.is_file():
            files.append(p)
        elif p.is_dir():
            files += sorted(f for f in p.rglob("*.sql") if not SKIP_DIRS & set(f.parts))
        else:
            raise FileNotFoundError(p)
    return files


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Regras determinísticas de SQL (SR001-SR007).")
    ap.add_argument("paths", nargs="*", type=Path)
    ap.add_argument("--dialect", "-d", help="snowflake, bigquery, postgres, tsql, spark... (padrão: genérico)")
    ap.add_argument("--format", "-f", choices=["text", "json"], default="text")
    ap.add_argument("--disable", default="", help="regras a ignorar, separadas por vírgula (ex.: SR001,SR005)")
    ap.add_argument("--list-rules", action="store_true")
    ap.add_argument("--list-dialects", action="store_true")
    args = ap.parse_args(argv)

    if args.list_rules:
        print("\n".join((r.__doc__ or "").strip() for r in RULES))
        return 0
    if args.list_dialects:
        print(", ".join(sorted(d.value for d in sqlglot.Dialects if d.value)))
        return 0
    if not args.paths:
        ap.error("informe arquivos ou pastas .sql")

    try:
        files = collect(args.paths)
    except FileNotFoundError as e:
        print(f"Caminho não encontrado: {e}", file=sys.stderr)
        return 2
    disabled = {r.strip() for r in args.disable.split(",") if r.strip()}
    findings, notes = [], []
    for f in files:
        fs, ns = check(f.read_text(encoding="utf-8-sig", errors="replace"), f.as_posix(), args.dialect, disabled)
        findings += fs
        notes += ns

    if args.format == "json":
        print(json.dumps({"files": [f.as_posix() for f in files], "findings": [asdict(f) for f in findings], "notes": notes},
                         ensure_ascii=False, indent=2))
    else:
        for f in findings:
            print(f"{f.file}:{f.line}  {f.severity:<7} {f.rule}  {f.message}\n    -> {f.suggestion}")
        for n in notes:
            print(f"nota: {n}")
        print(f"{len(files)} arquivo(s), {len(findings)} achado(s).")
    return 1 if any(f.severity == "error" for f in findings) else 0


if __name__ == "__main__":
    sys.exit(main())
