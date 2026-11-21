"""Rule registry: load rules from YAML and check every required key is present."""
from pathlib import Path

import yaml

_ROOT = Path(__file__).resolve().parent.parent.parent
REQUIRED_KEYS = (
    "id", "source_document", "clause", "effective_date", "geography",
    "unit", "requirement", "version", "verified",
)


def load_rules(path="config/rules.yaml") -> list[dict]:
    """Load rules; raise ValueError naming the rule id and any missing keys.

    A key present with a null value is allowed.
    """
    p = Path(path)
    if not p.is_absolute() and not p.exists():
        p = _ROOT / p
    with open(p, encoding="utf-8") as f:
        rules = yaml.safe_load(f) or []
    for i, rule in enumerate(rules):
        missing = [k for k in REQUIRED_KEYS if k not in rule]
        if missing:
            raise ValueError(f"rule {rule.get('id', f'#{i}')} is missing keys: {missing}")
    return rules
