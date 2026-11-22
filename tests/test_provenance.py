import csv

from evidence.provenance import register_snapshot, verify_manifest


def test_register_then_verify(tmp_path):
    f = tmp_path / "raw" / "ocm" / "a.json"; f.parent.mkdir(parents=True); f.write_text("{}")
    m = tmp_path / "manifest.csv"
    sid = register_snapshot(f, "ocm", "https://example.org", "CC-BY", "2026-11-23", manifest=m)
    assert sid.startswith("ocm-2026-11-23-")
    assert verify_manifest(m, raw_root=tmp_path / "raw") == []


def test_verify_reports_changed_and_unregistered(tmp_path):
    raw = tmp_path / "raw"; raw.mkdir(); m = tmp_path / "manifest.csv"
    a = raw / "a.csv"; a.write_text("x"); register_snapshot(a, "bee", "u", "l", "2026-11-23", manifest=m)
    a.write_text("changed"); (raw / "b.csv").write_text("y")
    problems = verify_manifest(m, raw_root=raw)
    assert any("a.csv" in p and "hash" in p for p in problems)
    assert any("b.csv" in p and "unregistered" in p for p in problems)


def test_verify_reports_missing_file(tmp_path):
    raw = tmp_path / "raw"; raw.mkdir(); m = tmp_path / "manifest.csv"
    a = raw / "a.csv"; a.write_text("x"); register_snapshot(a, "bee", "u", "l", "2026-11-23", manifest=m)
    a.unlink()
    assert any("a.csv" in p and "missing" in p for p in verify_manifest(m, raw_root=raw))


def test_markdown_notes_are_ignored(tmp_path):
    raw = tmp_path / "raw"; raw.mkdir(); m = tmp_path / "manifest.csv"
    a = raw / "a.csv"; a.write_text("x"); register_snapshot(a, "bee", "u", "l", "2026-11-23", manifest=m)
    (raw / "UNAVAILABLE.md").write_text("note")
    assert verify_manifest(m, raw_root=raw) == []


def test_reregister_replaces_row_and_path_is_relative(tmp_path):
    raw = tmp_path / "raw"; raw.mkdir(); m = tmp_path / "manifest.csv"
    a = raw / "a.csv"; a.write_text("x"); register_snapshot(a, "bee", "u", "l", "2026-11-23", manifest=m)
    a.write_text("y"); sid = register_snapshot(a, "bee", "u", "l", "2026-11-24", manifest=m)
    with m.open(newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 1 and rows[0]["snapshot_id"] == sid
    assert rows[0]["path"] == "raw/a.csv"
    assert verify_manifest(m, raw_root=raw) == []
