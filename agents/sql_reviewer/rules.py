"""Camada determinística: regras objetivas sobre a árvore sintática (AST) do SQL.

Por que ter regras se já temos um LLM?
- São grátis, instantâneas e dão sempre o mesmo resultado (o LLM não).
- Rodam sem chave de API (`--no-llm`), então servem até como lint no CI.
- O LLM recebe estes achados e foca no que regra fixa não pega (semântica).

Como funciona: o `sqlglot` lê o SQL no dialeto informado e devolve uma árvore de
nós (`exp.Select`, `exp.Join`, `exp.Where`...). Cada regra percorre essa árvore
procurando um padrão. Para adicionar uma regra: escreva uma função
`def rule_xxx(stmt) -> list[Hit]` e registre-a em `RULES`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterator

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError, TokenError
from sqlglot.tokens import TokenType

from core.output import Finding

# Dialetos aceitos pelo sqlglot (snowflake, bigquery, postgres, tsql, spark, duckdb...).
SUPPORTED_DIALECTS = sorted(d.value for d in sqlglot.Dialects if d.value)


@dataclass
class Hit:
    node: exp.Expression
    rule: str
    severity: str
    category: str
    message: str
    suggestion: str = ""


@dataclass
class ParsedStatement:
    expression: exp.Expression
    start_line: int  # linha (no arquivo) onde o statement começa
    sql: str


@dataclass
class ParseResult:
    statements: list[ParsedStatement]
    errors: list[tuple[int, str]]  # (linha, mensagem) de statements que não parsearam


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------


def parse_sql(sql: str, dialect: str | None) -> ParseResult:
    """Divide o arquivo em statements e parseia cada um separadamente.

    Parsear um a um permite que um statement com sintaxe exótica não impeça a
    análise dos outros. As linhas são ajustadas para a posição real no arquivo.
    """
    try:
        tokens = sqlglot.tokenize(sql, read=dialect)
    except TokenError as e:
        return ParseResult([], [(1, f"não foi possível tokenizar o arquivo: {e}")])

    chunks: list[list] = [[]]
    for tok in tokens:
        if tok.token_type == TokenType.SEMICOLON:
            chunks.append([])
        else:
            chunks[-1].append(tok)

    statements, errors = [], []
    for chunk in chunks:
        if not chunk:
            continue
        start_line = chunk[0].line
        # Começa no início da linha para que colunas/linhas relativas fiquem coerentes.
        line_start = sql.rfind("\n", 0, chunk[0].start) + 1
        text = sql[line_start : chunk[-1].end + 1]
        try:
            parsed = [e for e in sqlglot.parse(text, read=dialect) if e is not None]
        except (ParseError, TokenError) as e:
            errors.append((start_line, _first_error(e)))
            continue
        for expression in parsed:
            _shift_lines(expression, start_line - 1)
            statements.append(ParsedStatement(expression, start_line, text))
    return ParseResult(statements, errors)


def _first_error(e: Exception) -> str:
    errs = getattr(e, "errors", None)
    if errs:
        first = errs[0]
        return f"{first.get('description')} perto de '{first.get('highlight')}'"
    return str(e).splitlines()[0]


def _shift_lines(root: exp.Expression, offset: int) -> None:
    if not offset:
        return
    for node in root.walk():
        meta = getattr(node, "_meta", None)
        if meta and "line" in meta:
            meta["line"] += offset


def line_of(node: exp.Expression, default: int) -> int:
    """Linha de um nó: a do primeiro descendente que guarda posição (identificadores, *)."""
    for n in node.walk():
        meta = getattr(n, "_meta", None)
        if meta and "line" in meta:
            return meta["line"]
    return default


# ---------------------------------------------------------------------------
# Regras
# ---------------------------------------------------------------------------


def rule_select_star(stmt: exp.Expression) -> Iterator[Hit]:
    """SR001: SELECT * / t.* fora de COUNT(*) e de EXISTS."""
    for star in stmt.find_all(exp.Star):
        parent = star.parent
        if isinstance(parent, exp.Column):  # t.*
            parent = parent.parent
        if not isinstance(parent, exp.Select):
            continue  # COUNT(*) e afins
        if parent.find_ancestor(exp.Exists):
            continue  # EXISTS (SELECT * ...) é idiomático
        yield Hit(
            star,
            "SR001",
            "warning",
            "maintainability",
            "SELECT * traz todas as colunas: quebra silenciosamente quando a tabela de origem muda "
            "e, em warehouses colunares, lê (e cobra) colunas que ninguém usa.",
            "Liste explicitamente as colunas necessárias.",
        )


def rule_join_without_condition(stmt: exp.Expression) -> Iterator[Hit]:
    """SR002: JOIN sem ON/USING (produto cartesiano acidental)."""
    for join in stmt.find_all(exp.Join):
        if join.args.get("on") is not None or join.args.get("using"):
            continue
        if isinstance(join.this, (exp.Unnest, exp.Lateral)) or join.this.find(exp.Unnest):
            continue  # UNNEST/LATERAL não precisam de condição
        select = join.find_ancestor(exp.Select)
        has_where = bool(select and select.args.get("where"))
        if (join.args.get("kind") or "").upper() == "CROSS":
            yield Hit(
                join,
                "SR002",
                "info",
                "cardinality",
                "CROSS JOIN explícito: o número de linhas é o produto das duas tabelas.",
                "Confirme que o produto cartesiano é intencional e que a tabela da direita é pequena.",
            )
        elif has_where:
            yield Hit(
                join,
                "SR002",
                "info",
                "readability",
                "Join implícito (tabelas separadas por vírgula ou JOIN sem ON): a condição está no WHERE, "
                "onde é fácil esquecê-la ou quebrá-la ao editar.",
                "Use JOIN ... ON <condição> explícito.",
            )
        else:
            yield Hit(
                join,
                "SR002",
                "error",
                "cardinality",
                "Join sem nenhuma condição (nem ON, nem WHERE): produto cartesiano. "
                "Com tabelas grandes isso multiplica as linhas e o custo.",
                "Adicione JOIN ... ON <chave> = <chave>, ou use CROSS JOIN se for intencional.",
            )


def rule_dml_without_where(stmt: exp.Expression) -> Iterator[Hit]:
    """SR003: DELETE/UPDATE sem WHERE."""
    if isinstance(stmt, (exp.Delete, exp.Update)) and not stmt.args.get("where"):
        verb = "DELETE" if isinstance(stmt, exp.Delete) else "UPDATE"
        yield Hit(
            stmt,
            "SR003",
            "error",
            "correctness",
            f"{verb} sem WHERE afeta todas as linhas da tabela.",
            "Adicione um WHERE. Se a intenção é limpar a tabela inteira, use TRUNCATE e deixe isso explícito.",
        )


def rule_order_by_in_subquery(stmt: exp.Expression) -> Iterator[Hit]:
    """SR004: ORDER BY dentro de subquery/CTE sem LIMIT (ordem não é garantida no resultado final)."""
    for select in stmt.find_all(exp.Select):
        if select is stmt or not select.args.get("order") or select.args.get("limit"):
            continue
        if select.find_ancestor(exp.Subquery, exp.CTE) is None:
            continue
        if select.find_ancestor(exp.Window):
            continue
        yield Hit(
            select.args["order"],
            "SR004",
            "info",
            "performance",
            "ORDER BY dentro de subquery/CTE sem LIMIT: a maioria dos bancos não garante essa ordem "
            "no resultado final, então o custo da ordenação é desperdiçado.",
            "Remova o ORDER BY interno e ordene só na query externa (ou adicione LIMIT, se for um top-N).",
        )


_COMPARISONS = (exp.EQ, exp.NEQ, exp.GT, exp.GTE, exp.LT, exp.LTE)


def rule_function_on_filtered_column(stmt: exp.Expression) -> Iterator[Hit]:
    """SR005: função sobre coluna no WHERE (ex.: DATE(col) = '...') impede pruning/índices."""
    for where in stmt.find_all(exp.Where):
        for cmp in where.find_all(*_COMPARISONS):
            for side, other in ((cmp.left, cmp.right), (cmp.right, cmp.left)):
                if (
                    isinstance(side, exp.Func)
                    and not isinstance(side, (exp.AggFunc, exp.Coalesce))
                    and side.find(exp.Column) is not None
                    and other.find(exp.Column) is None
                    and other.find(exp.Select) is None
                ):
                    yield Hit(
                        side,
                        "SR005",
                        "info",
                        "performance",
                        f"Função aplicada à coluna no filtro (`{side.sql()}`): o banco precisa calcular a "
                        "função linha a linha e não consegue usar partição/clustering/índice da coluna.",
                        "Reescreva como intervalo sobre a coluna crua, ex.: col >= '2024-01-01' AND col < '2024-01-02'.",
                    )
                    break


def rule_not_in_subquery(stmt: exp.Expression) -> Iterator[Hit]:
    """SR006: NOT IN (SELECT ...) retorna vazio se a subquery tiver algum NULL."""
    for not_ in stmt.find_all(exp.Not):
        inner = not_.this
        if isinstance(inner, exp.In) and inner.args.get("query") is not None:
            yield Hit(
                not_,
                "SR006",
                "warning",
                "null-handling",
                "NOT IN com subquery: se a subquery devolver um único NULL, a condição nunca é verdadeira "
                "e a query retorna zero linhas, sem erro.",
                "Use NOT EXISTS (SELECT 1 FROM ... WHERE ...) ou filtre NULLs na subquery.",
            )


def rule_leading_wildcard_like(stmt: exp.Expression) -> Iterator[Hit]:
    """SR007: LIKE '%...' não usa índice e força varredura completa."""
    for like in stmt.find_all(exp.Like, exp.ILike):
        pattern = like.expression
        if isinstance(pattern, exp.Literal) and pattern.is_string and pattern.this.startswith("%"):
            yield Hit(
                like,
                "SR007",
                "info",
                "performance",
                f"LIKE com curinga no início (`{pattern.sql()}`): não aproveita índice/clustering, varre tudo.",
                "Se possível, filtre por prefixo, ou use busca textual/coluna normalizada.",
            )


RULES: list[Callable[[exp.Expression], Iterator[Hit]]] = [
    rule_select_star,
    rule_join_without_condition,
    rule_dml_without_where,
    rule_order_by_in_subquery,
    rule_function_on_filtered_column,
    rule_not_in_subquery,
    rule_leading_wildcard_like,
]

RULE_IDS = {
    "SR001": "select-star",
    "SR002": "join-without-condition",
    "SR003": "dml-without-where",
    "SR004": "order-by-in-subquery",
    "SR005": "function-on-filtered-column",
    "SR006": "not-in-subquery",
    "SR007": "leading-wildcard-like",
}


def run_rules(sql: str, file: str, dialect: str | None, disabled: set[str] | None = None) -> tuple[list[Finding], list[str]]:
    """Roda todas as regras num arquivo. Devolve (achados, notas)."""
    disabled = disabled or set()
    result = parse_sql(sql, dialect)
    findings: list[Finding] = []
    notes = [f"{file}:{line}: sqlglot não conseguiu ler este trecho ({msg}); só o LLM revisa essa parte." for line, msg in result.errors]

    for st in result.statements:
        for rule in RULES:
            for hit in rule(st.expression):
                if hit.rule in disabled:
                    continue
                findings.append(
                    Finding(
                        file=file,
                        line=line_of(hit.node, st.start_line),
                        severity=hit.severity,
                        rule=hit.rule,
                        category=hit.category,
                        message=hit.message,
                        suggestion=hit.suggestion,
                        source="rule",
                    )
                )
    return findings, notes
