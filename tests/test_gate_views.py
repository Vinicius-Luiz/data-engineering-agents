"""Testes do portão de qualidade e das views do lake/gold.duckdb, sobre um lake temporário, sem banco."""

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


def test_views_na_carga_mais_recente_sem_tocar_outros_bancos(lake):
    con = duckdb.connect(str(lake / "gold.duckdb"))
    con.execute("CREATE SCHEMA outro_bronze; CREATE VIEW outro_bronze.t AS SELECT 1 AS x")
    con.close()
    new = lake / "bronze" / "loja" / "public.cliente" / "load_date=2026-12-19"
    new.mkdir()
    pl.DataFrame({"id": [9], "nome": ["z"]}).write_parquet(new / "data.parquet")
    assert lv.build("loja", lake) == {"loja_bronze": 1}
    con = duckdb.connect(str(lake / "gold.duckdb"), read_only=True)
    assert con.execute("SELECT id FROM loja_bronze.cliente").fetchall() == [(9,)]
    assert con.execute("SELECT x FROM outro_bronze.t").fetchall() == [(1,)]
