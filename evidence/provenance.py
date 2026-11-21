"""Snapshot manifest: every file under data/raw/ is registered with its sha256."""
from __future__ import annotations

import csv
import hashlib
import os
from pathlib import Path

COLUMNS = ["snapshot_id", "source", "url", "retrieved_on", "licence", "sha256", "path"]


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _read(manifest: Path) -> list[dict]:
    if not manifest.exists():
        return []
    with manifest.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _rel(path: Path, manifest: Path) -> str:
    base = manifest.resolve().parent
    p = path.resolve()
    try:
        return p.relative_to(base).as_posix()
    except ValueError:
        return Path(os.path.relpath(p, base)).as_posix()


def register_snapshot(path, source_name, url, licence, retrieved_on,
                      manifest="data/manifest.csv") -> str:
    """Hash `path`, add (or replace) its manifest row, return the snapshot_id."""
    path, manifest = Path(path), Path(manifest)
    digest = _sha256(path)
    sid = f"{source_name}-{retrieved_on}-{digest[:8]}"
    rel = _rel(path, manifest)
    rows = [r for r in _read(manifest) if r["path"] != rel]
    rows.append({"snapshot_id": sid, "source": source_name, "url": url,
                 "retrieved_on": retrieved_on, "licence": licence,
                 "sha256": digest, "path": rel})
    manifest.parent.mkdir(parents=True, exist_ok=True)
    with manifest.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    return sid


def verify_manifest(manifest, raw_root="data/raw") -> list[str]:
    """Return problems: changed hash, missing file, or unregistered file.

    Markdown notes (*.md) under raw_root are human notes, not snapshots, and
    are ignored.
    """
    manifest, raw_root = Path(manifest), Path(raw_root)
    base = manifest.resolve().parent
    problems: list[str] = []
    registered: set[Path] = set()
    for r in _read(manifest):
        f = (base / r["path"]).resolve()
        registered.add(f)
        if not f.exists():
            problems.append(f"{r['path']}: missing file")
        elif _sha256(f) != r["sha256"]:
            problems.append(f"{r['path']}: hash changed since registration")
    if raw_root.exists():
        for f in sorted(raw_root.rglob("*")):
            if f.is_file() and f.suffix.lower() != ".md" and f.resolve() not in registered:
                problems.append(f"{f.name}: unregistered file under {raw_root}")
    return problems
