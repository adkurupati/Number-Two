"""config.yaml, with an optional second file on top and ${NAME} filled in from .env."""

import os
import re
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent


def _merge(base, changes, where=""):
    out = dict(base)
    for key, value in changes.items():
        if key not in base:
            raise SystemExit(f"config: unknown setting '{where}{key}'")
        if isinstance(base[key], dict):
            if not isinstance(value, dict):
                raise SystemExit(f"config: '{where}{key}' needs settings under it")
            out[key] = _merge(base[key], value, f"{where}{key}.")
        else:
            out[key] = value
    return out


def _fill(value):
    if isinstance(value, dict):
        return {k: _fill(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_fill(v) for v in value]
    if isinstance(value, str):
        return re.sub(r"\$\{(\w+)\}", _from_env, value)
    return value


def _from_env(match):
    name = match.group(1)
    if not os.environ.get(name):
        raise SystemExit(f"config: {name} is not set, add it to .env")
    return os.environ[name]


def load_config(path=None):
    load_dotenv(ROOT / ".env")
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text())
    if path:
        cfg = _merge(cfg, yaml.safe_load(Path(path).read_text()) or {})
    return _fill(cfg)
