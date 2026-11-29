"""Configuração em camadas: defaults do agente → arquivo do usuário → flags da CLI.

Cada camada sobrescreve só as chaves que define (merge profundo). Assim o usuário
pode criar um `.sql-reviewer.yaml` com só `dialect: bigquery` e herdar o resto.
"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import yaml

from core.output import SEVERITIES


class ConfigError(ValueError):
    pass


def deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(base)
    for key, value in (override or {}).items():
        if value is None:
            continue  # flag da CLI não informada: mantém o valor anterior
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ConfigError(f"{path} deve conter um mapa YAML no topo.")
    return data


def load_config(defaults_path: Path, user_path: Path | None = None, cli: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = load_yaml(defaults_path)
    if user_path:
        cfg = deep_merge(cfg, load_yaml(user_path))
    cfg = deep_merge(cfg, cli or {})
    validate(cfg)
    return cfg


def validate(cfg: dict[str, Any]) -> None:
    for key in ("min_severity", "fail_on"):
        value = cfg.get(key)
        if value is not None and value not in SEVERITIES + ("never",):
            raise ConfigError(f"'{key}' inválido: {value}. Use um de {SEVERITIES}.")
    if cfg.get("mode") not in (None, "workflow", "agent"):
        raise ConfigError("'mode' deve ser 'workflow' ou 'agent'.")
    limits = cfg.get("limits", {})
    for key in ("max_iterations", "max_total_tokens", "max_file_chars"):
        if key in limits and (not isinstance(limits[key], int) or limits[key] <= 0):
            raise ConfigError(f"limits.{key} deve ser um inteiro positivo.")
