"""Ferramentas de arquivo, presas a uma pasta raiz (sandbox).

Segurança: o modelo pode pedir qualquer caminho, inclusive `../../.env` (por erro ou
por prompt injection vinda do conteúdo revisado). Por isso todo caminho é resolvido e
validado contra a raiz antes de ser lido. Só leitura: nenhuma ferramenta aqui escreve.
"""

from __future__ import annotations

from pathlib import Path

from core.tools import Tool

BLOCKED_NAMES = {".env", ".git", ".venv", "node_modules", "__pycache__"}


class SandboxError(PermissionError):
    pass


def resolve_inside(root: Path, relative: str) -> Path:
    """Resolve `relative` dentro de `root`, recusando qualquer coisa fora dela."""
    root = root.resolve()
    target = (root / relative).resolve()
    if target != root and root not in target.parents:
        raise SandboxError(f"Acesso negado: '{relative}' está fora da pasta permitida.")
    if any(part in BLOCKED_NAMES for part in target.relative_to(root).parts):
        raise SandboxError(f"Acesso negado: '{relative}' é um caminho bloqueado.")
    return target


def make_file_tools(root: Path, extensions: tuple[str, ...] = (".sql",), max_files: int = 200) -> list[Tool]:
    root = Path(root)

    def list_files(subdir: str = ".") -> list[str]:
        base = resolve_inside(root, subdir)
        files = [
            str(p.relative_to(root.resolve())).replace("\\", "/")
            for p in sorted(base.rglob("*"))
            if p.is_file() and p.suffix.lower() in extensions and not (set(p.parts) & BLOCKED_NAMES)
        ]
        return files[:max_files]

    def read_file(path: str, start_line: int = 1, end_line: int | None = None) -> str:
        target = resolve_inside(root, path)
        if target.suffix.lower() not in extensions:
            raise SandboxError(f"Só é permitido ler arquivos {extensions}.")
        lines = target.read_text(encoding="utf-8-sig", errors="replace").splitlines()
        end = end_line or len(lines)
        chunk = lines[max(start_line, 1) - 1 : end]
        return "\n".join(f"{i:>4} | {line}" for i, line in enumerate(chunk, start=max(start_line, 1)))

    return [
        Tool(
            name="list_files",
            description=f"Lista os arquivos {', '.join(extensions)} do projeto (caminhos relativos). "
            "Use para descobrir onde estão tabelas/views referenciadas na query.",
            parameters={
                "type": "object",
                "properties": {"subdir": {"type": "string", "description": "Subpasta relativa. Padrão: raiz."}},
                "additionalProperties": False,
            },
            func=list_files,
        ),
        Tool(
            name="read_file",
            description="Lê um arquivo do projeto, com números de linha. Use para ver a definição de uma "
            "tabela/view usada pela query revisada (ex.: para saber a granularidade antes de um join).",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Caminho relativo, como retornado por list_files."},
                    "start_line": {"type": "integer", "minimum": 1},
                    "end_line": {"type": "integer", "minimum": 1},
                },
                "required": ["path"],
                "additionalProperties": False,
            },
            func=read_file,
        ),
    ]
