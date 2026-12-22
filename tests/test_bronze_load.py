"""Testes da carga bronze sem banco: leitura do contrato, SQL de origem, .env e CLI."""

import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "pipelines"))
import bronze_load as bl  # noqa: E402

def test_every_project_contract_lists_its_tables():
    # Um teste só para todos os bancos: banco novo não vira teste novo.
    for path in sorted(ROOT.glob("contracts/*/contract.odcs.yaml")):
        c = yaml.safe_load(path.read_text(encoding="utf-8"))
        objects = bl.tables(c)
        assert list(objects) == [o["name"] for o in c["schema"]], path
        assert all(schema and cols for schema, _, cols in objects.values()), path


def test_schema_comes_from_physical_name_or_server():
    c = {"servers": [{"type": "postgresql", "database": "d", "schema": "padrao"}],
         "schema": [{"name": "a", "physicalName": "x.a", "properties": [{"name": "id"}]},
                    {"name": "b", "properties": [{"name": "id"}]}]}
    assert bl.tables(c) == {"a": ("x", "a", ["id"]), "b": ("padrao", "b", ["id"])}


def test_source_select_quotes_per_engine():
    assert bl.select_sql("postgresql", "s", "t", ["a", "b"]) == 'SELECT "a", "b" FROM "s"."t"'
    assert bl.select_sql("sqlserver", "dbo", "Posts", ["Id"]) == "SELECT [Id] FROM [dbo].[Posts]"


@pytest.mark.parametrize("srv", [{}, {"type": "mysql", "database": "d"}, {"type": "postgresql"}])
def test_unsupported_server_fails_loudly(srv):
    with pytest.raises(bl.ContractError):
        bl.server({"servers": [srv]})


def test_env_loader_strips_quotes_and_comments(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text('BL_A="com # dentro"\nBL_B=valor # comentário\nBL_C=\n', encoding="utf-8")
    for k in ("BL_A", "BL_B", "BL_C"):
        monkeypatch.delenv(k, raising=False)
    bl.load_env(env)
    import os
    assert os.environ["BL_A"] == "com # dentro" and os.environ["BL_B"] == "valor" and "BL_C" not in os.environ


def test_cli_list_and_unknown_table(capsys):
    contract = ROOT / "contracts/db_employees/contract.odcs.yaml"
    assert bl.main(["--contract", str(contract), "--list"]) == 0
    assert capsys.readouterr().out.split() == ["department", "department_employee", "employee", "salary", "title"]
    assert bl.main(["--contract", str(contract), "--table", "nao_existe"]) == 2
