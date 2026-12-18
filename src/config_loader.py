"""Configuration loader and path resolution for FoodWise."""

from pathlib import Path
from typing import Any, Dict
import yaml


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_config(config_path: str | Path | None = None) -> Dict[str, Any]:
    """Load and validate project configuration from YAML."""
    path = Path(config_path) if config_path else PROJECT_ROOT / "config" / "config.yaml"
    if not path.exists():
        raise FileNotFoundError(f"Configuration file not found: {path}")

    with open(path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    if not isinstance(cfg, dict) or "paths" not in cfg:
        raise ValueError("Invalid configuration structure: missing 'paths' section.")

    # Resolve all configured directories relative to project root
    resolved_paths = {}
    for key, rel_path in cfg["paths"].items():
        abs_path = (PROJECT_ROOT / rel_path).resolve()
        abs_path.mkdir(parents=True, exist_ok=True)
        resolved_paths[key] = abs_path
    cfg["resolved_paths"] = resolved_paths
    cfg["project_root"] = PROJECT_ROOT
    return cfg
