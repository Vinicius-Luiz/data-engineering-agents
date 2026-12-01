"""Extrai queries SQL de notebooks Jupyter (.ipynb) para arquivos .sql.

Encontra, nas cÃ©lulas de cÃ³digo:
  - atribuiÃ§Ãµes a variÃ¡veis cujo nome comeÃ§a com SQL (ex.: SQL_101 = '''SELECT ...''')
  - strings literais passadas para *.sql(...) (ex.: spark.sql('''SELECT ...'''))
  - cÃ©lulas %%sql

Strings de template (`.format()`) tÃªm os placeholders `{}` / `{0}` / `{nome}` trocados:
  - em posiÃ§Ã£o de valor (depois de =, <, >, (, ',', /, *, +, -, IN, LIMIT...) â†’ `__PARAM_N__`
  - em posiÃ§Ã£o de fragmento (ex.: um "AND col = 'x'" opcional) â†’ comentÃ¡rio `/* PARAM_N: fragmento */`
Cada arquivo traz um cabeÃ§alho dizendo de onde veio e quais placeholders foram trocados.

Uso:
    python scripts/extract_sql_from_notebooks.py <pasta_ou_notebook> <pasta_destino> [--dialect spark]
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path

SQL_START = re.compile(r"^\s*(--[^\n]*\n\s*)*(SELECT|WITH|INSERT|UPDATE|DELETE|MERGE|CREATE|ALTER|DROP)\b", re.IGNORECASE)
PLACEHOLDER = re.compile(r"\{(\w*)\}")
VALUE_CONTEXT = re.compile(r"([=<>(,/*+\-%]|\b(IN|LIMIT|BETWEEN|AND|OR|THEN|ELSE|WHEN|LIKE|BY|AS|OVER|FROM|JOIN|SELECT))\s*$", re.IGNORECASE)


def looks_like_sql(text: str) -> bool:
    return bool(SQL_START.match(text))


def replace_placeholders(sql: str) -> tuple[str, list[str]]:
    notes: list[str] = []
    out, last, n = [], 0, 0
    for m in PLACEHOLDER.finditer(sql):
        n += 1
        out.append(sql[last : m.start()])
        last = m.end()
        context = sql[: m.start()]
        name = m.group(1) or str(n - 1)
        # Fragmento: placeholder sozinho na linha, ou sem operador/palavra-chave antes dele.
        alone_on_line = context.rsplit("\n", 1)[-1].strip() == "" and sql[m.end() :].split("\n", 1)[0].strip() == ""
        quoted = context.endswith("'") and sql[m.end() : m.end() + 1] == "'"
        if quoted:  # '{0}' → string literal '__PARAM_1__'
            out.append(f"__PARAM_{n}__")
            notes.append(f"__PARAM_{n}__ ({{{name}}}): valor de texto passado via .format()")
        elif alone_on_line or not VALUE_CONTEXT.search(context):
            out.append(f"/* PARAM_{n}: fragmento ({{{name}}}) */")
            notes.append(f"PARAM_{n} ({{{name}}}): fragmento SQL opcional (ex.: filtro AND ...), omitido")
        else:
            out.append(f"__PARAM_{n}__")
            notes.append(f"__PARAM_{n}__ ({{{name}}}): valor passado via .format()")
    out.append(sql[last:])
    return "".join(out), notes


def strings_in_cell(src: str) -> list[tuple[str, str]]:
    """Devolve [(rÃ³tulo, sql)] de uma cÃ©lula de cÃ³digo."""
    if src.lstrip().startswith("%%sql"):
        return [("sql_magic", src.lstrip()[5:].strip())]
    # Remove magics/shell de linha (%pip, !ls) que quebrariam o ast.
    clean = "\n".join("" if ln.lstrip().startswith(("%", "!")) else ln for ln in src.splitlines())
    try:
        tree = ast.parse(clean)
    except SyntaxError:
        return []
    found: list[tuple[str, str]] = []
    seen: set[str] = set()
    # Constantes simples da célula (ex.: num_results = 10), usadas para resolver f-strings.
    consts: dict[str, object] = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, (int, float, str)):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    consts[t.id] = node.value.value

    def as_text(node: ast.AST) -> str | None:
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value
        if isinstance(node, ast.JoinedStr):  # f'''...{x}...'''
            parts = []
            for v in node.values:
                if isinstance(v, ast.Constant):
                    parts.append(str(v.value))
                elif isinstance(v, ast.FormattedValue) and isinstance(v.value, ast.Name) and v.value.id in consts:
                    parts.append(str(consts[v.value.id]))
                else:
                    parts.append("{}")  # expressão dinâmica: vira placeholder
            return "".join(parts)
        # '''...'''.format(...) → usa o template
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "format":
            return as_text(node.func.value)
        return None

    def add(label: str, node: ast.AST) -> None:
        text = as_text(node)
        if text and looks_like_sql(text):
            text = text.strip()
            if text not in seen:
                seen.add(text)
                found.append((label, text))

    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id.upper().startswith("SQL"):
                    add(t.id, node.value)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "sql" and node.args:
            add("inline", node.args[0])
    return found


def extract(notebook: Path, dest: Path, root: Path) -> list[Path]:
    data = json.loads(notebook.read_text(encoding="utf-8"))
    written: list[Path] = []
    inline_count = 0
    for i, cell in enumerate(data.get("cells", [])):
        if cell.get("cell_type") != "code":
            continue
        src = "".join(cell.get("source", []))
        for label, sql in strings_in_cell(src):
            if label in ("inline", "sql_magic"):
                inline_count += 1
                label = f"inline_{inline_count:02d}"
            body, notes = replace_placeholders(sql)
            name = f"{notebook.stem}__{label}.sql"
            header = [f"-- Origem: {notebook.relative_to(root).as_posix()} (cÃ©lula {i})", f"-- Nome no notebook: {label}"]
            header += [f"-- Placeholder: {n}" for n in notes]
            if not body.rstrip().endswith(";"):
                body = body.rstrip() + ";"
            path = dest / name
            path.write_text("\n".join(header) + "\n\n" + body + "\n", encoding="utf-8")
            written.append(path)
    return written


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", type=Path)
    ap.add_argument("dest", type=Path)
    args = ap.parse_args(argv)

    src = args.source.resolve()
    notebooks = [src] if src.is_file() else sorted(p for p in src.rglob("*.ipynb") if ".ipynb_checkpoints" not in p.parts)
    root = src.parent if src.is_file() else src
    args.dest.mkdir(parents=True, exist_ok=True)
    total = 0
    for nb in notebooks:
        files = extract(nb, args.dest, root)
        total += len(files)
        print(f"{nb.relative_to(root)}: {len(files)} query(s)")
    print(f"{total} arquivo(s) .sql em {args.dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
