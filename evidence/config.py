"""Settings loader. Every default lives in config/defaults.yaml."""
from pathlib import Path

import yaml

_ROOT = Path(__file__).resolve().parent.parent


def load_settings(path: str = "config/defaults.yaml") -> dict:
    """Load the YAML settings as a nested dict.

    A relative path is tried as given, then relative to the project root, so
    callers work from any directory.
    """
    p = Path(path)
    if not p.is_absolute() and not p.exists():
        p = _ROOT / p
    with open(p, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_connectors(path: str = "config/connectors.yaml") -> list[dict]:
    """Connector standard per vehicle type (information only, not used by the verdicts)."""
    return load_settings(path)["connectors"]
