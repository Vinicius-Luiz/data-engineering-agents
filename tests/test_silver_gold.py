"""Testes da prata (padrão do lake) e do ouro (receitas SQL) sobre um lake temporário, sem banco."""

import datetime as dt
import json
import sys
from pathlib import Path

import polars as pl
import pytest
import yaml

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "pipelines"))
import gold_build as gb  # noqa: E402
import silver_transform as st  # noqa: E402

CONTRACT = {"servers": [{"type": "postgresql", "database": "loja", "schema": "public"}],
            "schema": [{"name": "cliente", "properties": [{"name": "id", "primaryKey": True},
                                                          {"name": "nome"}, {"name": "visto"}, {"name": "nivel"}]}]}


def bronze(lake: Path, df: pl.DataFrame, load_date="2026-12-18"):
    part = lake / "bronze" / "loja" / "public.cliente" / f"load_date={load_date}"
    part.mkdir(parents=True)
    df.write_parquet(part / "data.parquet")


@pytest.fixture
def contract(tmp_path):
    path = tmp_path / "contract.odcs.yaml"
    path.write_text(yaml.safe_dump(CONTRACT), encoding="utf-8")
    return path


def sample(ids=(1, 2, 3, 4)):
    n = len(ids)
    return pl.DataFrame({
        "id": list(ids),
        "nome": ["  Ana ", "", "NULL", "Bia\n"][:n],
        "visto": [dt.datetime(2022, 2, 15, 6, 34, 33)] * n,          # 06:34:33 em São Paulo (-03)
        "nivel": [1, 2, 3, 255][:n],
    }, schema_overrides={"nivel": pl.UInt8}).with_columns(pl.col("visto").dt.replace_time_zone("America/Sao_Paulo"))


def test_silver_applies_the_lake_standard(tmp_path, contract):
    lake = tmp_path / "lake"
    bronze(lake, sample())
    m = st.transform(contract, "cliente", lake)
    df = pl.read_parquet(lake / "silver" / "loja" / "public.cliente" / "load_date=2026-12-18" / "data.parquet")
    assert df["nome"].to_list() == ["Ana", None, "NULL", "Bia\n"]          # regras 1, 2 e 3; quebra de linha fica
    assert df.schema["visto"] == pl.Datetime("us")                          # regra 4: UTC sem fuso
    assert df["visto"][0] == dt.datetime(2022, 2, 15, 9, 34, 33)
    assert df.schema["nivel"] == pl.Int16 and df["nivel"].max() == 255      # regra 7
    assert m["changes"] == {"nome: espacos_nas_pontas": 1, "nome: vazio_para_nulo": 1, "visto: fuso_para_utc": 4}
    assert json.loads((lake / "silver" / "loja" / "public.cliente" / "load_date=2026-12-18" / "_load.json")
                      .read_text(encoding="utf-8"))["rows"] == 4


def test_silver_reads_only_the_latest_bronze(tmp_path, contract):
    lake = tmp_path / "lake"
    bronze(lake, sample((1,)), "2026-12-01")
    bronze(lake, sample((1, 2)), "2026-12-18")
    assert st.transform(contract, "cliente", lake)["load_date"] == "2026-12-18"


def test_silver_fails_on_duplicate_primary_key(tmp_path, contract):
    lake = tmp_path / "lake"
    bronze(lake, sample((1, 1, 2)))
    with pytest.raises(st.DuplicateKeyError):
        st.transform(contract, "cliente", lake)
    assert not (lake / "silver").exists() or not any((lake / "silver").rglob("data.parquet"))


def test_gold_builds_from_silver_with_source_names(tmp_path, contract, monkeypatch):
    lake = tmp_path / "lake"
    bronze(lake, sample())
    st.transform(contract, "cliente", lake)
    recipes = tmp_path / "gold"
    (recipes / "loja").mkdir(parents=True)
    (recipes / "loja" / "niveis.sql").write_text(
        "-- soma de inteiros vira HUGEINT no DuckDB\nSELECT COUNT(nome) AS com_nome, SUM(nivel) AS total FROM public.cliente",
        encoding="utf-8")
    monkeypatch.setattr(gb, "RECIPES", recipes)
    m = gb.build("loja", "niveis", "2026-12-18", lake)
    assert m["rows"] == 1 and m["silver"] == {"public.cliente": "load_date=2026-12-18"}
    out = pl.read_parquet(lake / "gold" / "loja" / "gold.niveis" / "load_date=2026-12-18" / "data.parquet")
    assert out.row(0) == (3, 261)
    assert out.schema["total"] == pl.Int64                                   # HUGEINT não vira DOUBLE


@pytest.mark.parametrize("sql", ["SELECT 1; SELECT 2", "DELETE FROM public.cliente", "COPY public.cliente TO 'x.csv'"])
def test_gold_recipe_must_be_a_single_select(tmp_path, monkeypatch, sql):
    (tmp_path / "loja").mkdir()
    (tmp_path / "loja" / "r.sql").write_text(sql, encoding="utf-8")
    monkeypatch.setattr(gb, "RECIPES", tmp_path)
    with pytest.raises(gb.RecipeError):
        gb.recipe("loja", "r")


RECIPES = sorted(gb.RECIPES.glob("*/*.sql"))


BLOCKED = {"northwind/freight_cost_by_customer", "AdventureWorks2025/salesperson_orders_report"}   # produto cartesiano (SR002)


@pytest.mark.parametrize("path", RECIPES, ids=lambda p: f"{p.parent.name}/{p.stem}")
def test_project_recipes_pass_the_gate_or_are_blocked(path):
    key = f"{path.parent.name}/{path.stem}"
    if key in BLOCKED:
        with pytest.raises(gb.RecipeError, match="SR002"):
            gb.recipe(path.parent.name, path.stem)
    else:
        assert gb.recipe(path.parent.name, path.stem)


@pytest.mark.parametrize("path", RECIPES, ids=lambda p: f"{p.parent.name}/{p.stem}")
def test_every_recipe_has_a_table_in_the_gold_contract(path):
    contract = yaml.safe_load((gb.ROOT / "contracts" / path.parent.name / "contract-gold.odcs.yaml").read_text(encoding="utf-8"))
    urls = {d["url"] for o in contract["schema"] for d in o.get("authoritativeDefinitions", [])}
    assert f"pipelines/gold/{path.parent.name}/{path.name}" in urls


def test_gate_blocks_cartesian_product(tmp_path, monkeypatch):
    (tmp_path / "loja").mkdir()
    (tmp_path / "loja" / "r.sql").write_text("SELECT * FROM public.a, public.b WHERE a.x > 0", encoding="utf-8")
    monkeypatch.setattr(gb, "RECIPES", tmp_path)
    with pytest.raises(gb.RecipeError, match="portão"):
        gb.recipe("loja", "r")


def test_empty_text_stays_empty_in_required_columns(tmp_path):
    contract = dict(CONTRACT, schema=[{"name": "cliente", "properties": [{"name": "id", "primaryKey": True},
                                                                         {"name": "nome", "required": True}]}])
    path = tmp_path / "c.yaml"
    path.write_text(yaml.safe_dump(contract), encoding="utf-8")
    lake = tmp_path / "lake"
    bronze(lake, pl.DataFrame({"id": [1, 2], "nome": ["  ", " Ana"]}))
    m = st.transform(path, "cliente", lake)
    df = pl.read_parquet(lake / "silver" / "loja" / "public.cliente" / "load_date=2026-12-18" / "data.parquet")
    assert df["nome"].to_list() == ["", "Ana"]                                 # o contrato promete não nulo
    assert "nome: vazio_para_nulo" not in m["changes"]


def test_float_money_becomes_exact_decimal(tmp_path):
    contract = dict(CONTRACT, schema=[{"name": "cliente", "properties": [
        {"name": "id", "primaryKey": True}, {"name": "frete", "logicalTypeOptions": {"multipleOf": 0.01}},
        {"name": "desconto"}]}])
    path = tmp_path / "c.yaml"
    path.write_text(yaml.safe_dump(contract), encoding="utf-8")
    lake = tmp_path / "lake"
    bronze(lake, pl.DataFrame({"id": [1, 2], "frete": [32.38, 0.02], "desconto": [0.05, 0.1]},
                              schema_overrides={"frete": pl.Float32, "desconto": pl.Float32}))
    st.transform(path, "cliente", lake)
    df = pl.read_parquet(lake / "silver" / "loja" / "public.cliente" / "load_date=2026-12-18" / "data.parquet")
    assert df.schema["frete"] == pl.Decimal(18, 2) and [str(v) for v in df["frete"]] == ["32.38", "0.02"]
    assert df.schema["desconto"] == pl.Float32                                   # sem multipleOf: fica como veio


@pytest.mark.parametrize("step,scale", [(0.01, 2), (0.1, 1), (0.001, 3), (0.05, None), (1, None)])
def test_money_scale_only_for_powers_of_ten(step, scale):
    assert st.money_scale({"logicalTypeOptions": {"multipleOf": step}}) == scale
