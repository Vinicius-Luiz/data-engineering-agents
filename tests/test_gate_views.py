"""Testes do portão de qualidade e das views do lake/lake.duckdb, sobre um lake temporário, sem banco."""

import logging
import sys
from pathlib import Path

import duckdb
import polars as pl
import pytest
import yaml

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "pipelines"))
import contract_gate as cg  # noqa: E402
import lake_views as lv  # noqa: E402


def contract(tmp_path, rule: dict, limitations: str = "") -> Path:
    doc = {"apiVersion": "v3.2.0", "kind": "DataContract", "id": "loja", "version": "0.1.0", "status": "draft",
           "description": {"limitations": limitations},
           "servers": [{"server": "s", "type": "postgresql", "database": "loja", "schema": "public"}],
           "schema": [{"name": "cliente", "physicalName": "public.cliente",
                       "properties": [{"name": "id", "logicalType": "integer", "required": True},
                                      {"name": "nome", "logicalType": "string"}],
                       "quality": [rule]}]}
    path = tmp_path / "contract.odcs.yaml"
    path.write_text(yaml.safe_dump(doc), encoding="utf-8")
    return path


@pytest.fixture
def lake(tmp_path):
    part = tmp_path / "lake" / "bronze" / "loja" / "public.cliente" / "load_date=2026-12-18"
    part.mkdir(parents=True)
    pl.DataFrame({"id": [1, 2, 3], "nome": ["a", None, "c"]}).write_parquet(part / "data.parquet")
    return tmp_path / "lake"


def nulos(severity):
    return {"id": "nome_sem_nulos", "metric": "nullValues", "arguments": {"properties": ["nome"]},
            "mustBe": 0, "severity": severity}


def test_regra_error_bloqueia(tmp_path, lake):
    ok, found = cg.gate(contract(tmp_path, nulos("error")), "bronze", None, lake)
    assert not ok and (logging.ERROR, "falhou: nome_sem_nulos: medido 1, esperado = 0") in found


def test_problema_conhecido_nao_bloqueia(tmp_path, lake):
    ok, found = cg.gate(contract(tmp_path, nulos("error"), "PROBLEMAS CONHECIDOS: nome_sem_nulos (1 nulo)."), "bronze", None, lake)
    assert ok and any(level == logging.WARNING and "conhecido" in msg for level, msg in found)


def test_warning_nao_bloqueia(tmp_path, lake):
    ok, _ = cg.gate(contract(tmp_path, nulos("warning")), "bronze", None, lake)
    assert ok


def test_regra_sql_no_dialeto_da_origem(tmp_path, lake):
    rule = {"id": "sem_nome_vazio", "type": "sql", "mustBe": 0, "severity": "error",
            "query": "SELECT COUNT(*) FROM public.cliente WHERE ISNULL(nome, '') = ''"}   # T-SQL
    path = contract(tmp_path, rule, "PROBLEMAS CONHECIDOS: sem_nome_vazio.")
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    doc["servers"][0]["type"] = "sqlserver"
    path.write_text(yaml.safe_dump(doc), encoding="utf-8")
    ok, found = cg.gate(path, "bronze", None, lake)
    assert ok and any("sem_nome_vazio: medido 1" in msg for _, msg in found)


def test_coluna_removida_bloqueia(tmp_path, lake):
    path = contract(tmp_path, {"id": "tem_linhas", "metric": "rowCount", "mustBeGreaterThan": 0, "severity": "error"})
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    doc["schema"][0]["properties"].append({"name": "email", "logicalType": "string"})
    path.write_text(yaml.safe_dump(doc), encoding="utf-8")
    ok, found = cg.gate(path, "bronze", None, lake)
    assert not ok and any(level == logging.ERROR and "COLUNA_REMOVIDA" in msg for level, msg in found)


def test_pasta_de_contratos_confere_todos_e_bloqueia_se_um_falha(tmp_path, lake):
    pasta = tmp_path / "gold"
    pasta.mkdir()
    contract(tmp_path, nulos("warning")).rename(pasta / "a.odcs.yaml")
    contract(tmp_path, nulos("error")).rename(pasta / "b.odcs.yaml")
    argv = ["--contract", str(pasta), "--layer", "bronze", "--database", "loja", "--lake", str(lake)]
    assert cg.main(argv) == 1
    (pasta / "b.odcs.yaml").unlink()
    assert cg.main(argv) == 0


def test_indice_dos_contratos_em_dia():
    sys.path.insert(0, str(ROOT / "tools"))
    import contract_index
    assert contract_index.main(["--check"]) == 0, "rode python tools/contract_index.py"


def ids(lake, sql):
    con = duckdb.connect(str(lake / "lake.duckdb"), read_only=True)
    try:
        return [r[0] for r in con.execute(sql).fetchall()]
    finally:
        con.close()


def test_views_schema_por_camada_sem_tocar_outros_bancos(lake):
    other = lake / "bronze" / "outra" / "public.cliente" / "load_date=2026-12-18"
    other.mkdir(parents=True)
    pl.DataFrame({"id": [7], "nome": ["o"]}).write_parquet(other / "data.parquet")
    assert lv.build("outra", lake) == {"bronze": 1}
    new = lake / "bronze" / "loja" / "public.cliente" / "load_date=2026-12-19"
    new.mkdir()
    pl.DataFrame({"id": [9], "nome": ["z"]}).write_parquet(new / "data.parquet")
    assert lv.build("loja", lake) == {"bronze": 1}
    assert ids(lake, "SELECT id FROM bronze.loja_cliente") == [9]               # carga mais recente
    assert ids(lake, "SELECT id FROM bronze.outra_cliente") == [7]              # outro banco intacto
    assert ids(lake, "SELECT schema_name FROM duckdb_schemas() WHERE schema_name IN ('bronze', 'silver', 'gold') "
                     "ORDER BY 1") == ["bronze", "gold", "silver"]


def test_view_so_muda_quando_o_job_roda_de_novo(lake):
    lv.build("loja", lake, ("bronze",))
    nova = lake / "bronze" / "loja" / "public.cliente" / "load_date=2026-12-19"
    nova.mkdir()
    pl.DataFrame({"id": [9], "nome": ["z"]}).write_parquet(nova / "data.parquet")
    assert ids(lake, "SELECT id FROM bronze.loja_cliente ORDER BY 1") == [1, 2, 3]   # carga nova ainda sem portão
    lv.build("loja", lake, ("bronze",))
    assert ids(lake, "SELECT id FROM bronze.loja_cliente") == [9]


def test_view_de_uma_tabela_so_e_caminho_do_wsl_vira_windows(lake):
    lv.build("loja", lake, ("bronze",))
    nova = lake / "bronze" / "loja" / "public.pedido" / "load_date=2026-12-19"
    nova.mkdir(parents=True)
    pl.DataFrame({"id": [5]}).write_parquet(nova / "data.parquet")
    assert lv.build("loja", lake, ("bronze",), table="pedido") == {"bronze": 1}     # nome curto também serve
    assert ids(lake, "SELECT view_name FROM duckdb_views() WHERE comment = 'loja' ORDER BY 1") == ["loja_cliente", "loja_pedido"]
    assert lv.windows_root("/mnt/c/Users/x/pipelines/airflow/../../lake") == "C:/Users/x/lake"
    assert lv.windows_root("C:/Users/x/lake") == "C:/Users/x/lake"
