import openpyxl
import yaml

from scripts.check_task25_evidence import cab_share, check, normalise, pilot_share, quote_on_page


def _pdf(path, pages):
    """Minimal valid PDF: one line of Helvetica text per page (no PDF library in the venv)."""
    n = len(pages)
    kids = [4 + 2 * i for i in range(n)]
    objs = ["<< /Type /Catalog /Pages 2 0 R >>",
            f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in kids)}] /Count {n} >>",
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    for i, text in enumerate(pages):
        stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET"
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                    f"/Resources << /Font << /F1 3 0 R >> >> /Contents {kids[i] + 1} 0 R >>")
        objs.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
    out, offsets = b"%PDF-1.4\n", []
    for i, obj in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{obj}\nendobj\n".encode()
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    path.write_bytes(out)
    return path


def _xlsx(path, rows):
    wb = openpyxl.Workbook()
    for r in rows:
        wb.active.append(r)
    wb.save(path)
    return path


def test_normalise_joins_hyphenated_breaks_and_quotes():
    assert normalise("Charging  sta-\ntion “7.4 kW” – AC") == normalise('charging station "7.4 kw" - ac')


def test_quote_matches_only_its_own_page(tmp_path):
    pdf = _pdf(tmp_path / "two.pdf", ["alpha beta gamma", "delta epsilon"])
    assert quote_on_page(pdf, 1, "beta gamma")
    assert not quote_on_page(pdf, 2, "beta gamma")
    assert quote_on_page(pdf, 2, "Delta  epsilon")


def test_html_ignores_script_text(tmp_path):
    page = tmp_path / "p.html"
    page.write_text('<html><body><p>visible words</p><script>var x = "hidden words";</script>'
                    "<style>.hidden-style{}</style></body></html>", encoding="utf-8")
    assert quote_on_page(page, None, "visible words")
    assert not quote_on_page(page, None, "hidden words")
    assert not quote_on_page(page, None, "hidden-style")


def test_cab_share_sums_string_totals(tmp_path):
    head = [("title",), ("S No", "Vehicle Class", "Month Wise"), (), ("", "", "JAN", "")]
    _xlsx(tmp_path / "MH12_2024.xlsx", head + [("1", "MOTOR CAB", "3", "178"), ("2", "MOTOR CAR", "207", "2,513"),
                                               ("3", "BUS", "1", "9")])
    _xlsx(tmp_path / "MH14_2024.xlsx", head + [("1", "MAXI CAB", "1", "1")])
    _xlsx(tmp_path / "state_fuel_till_today.xlsx", head + [("1", "MOTOR CAR", "5", "999")])   # not an RTO export
    r = cab_share(tmp_path)
    assert (r["motor_car"], r["motor_cab"], r["maxi_cab"]) == (2513, 178, 1)
    assert abs(r["share"] - 179 / 2692) < 1e-12


def test_pilot_share_uses_town_rows_over_district_total(tmp_path):
    cols = ("State", "District", "Subdistt", "Town/Village", "Ward", "EB", "Level", "Name", "TRU", "No_HH", "TOT_P")
    xlsx = _xlsx(tmp_path / "pca.xlsx", [
        cols,
        ("27", "521", "00000", "000000", "0000", "000000", "DISTRICT", "Pune", "Total", 1, 100),
        ("27", "521", "00000", "000000", "0000", "000000", "DISTRICT", "Pune", "Urban", 1, 60),
        ("27", "521", "04194", "802814", "0000", "000000", "TOWN", "Pune (M Corp.)", "Urban", 1, 30),
        ("27", "521", "04194", "802814", "0001", "000000", "WARD", "Pune WARD 1", "Urban", 1, 5),
        ("27", "521", "04193", "802811", "0000", "000000", "TOWN", "Pimpri Chinchwad (M Corp.)", "Urban", 1, 20),
    ])
    assert pilot_share(xlsx) == {"pmc": 30, "pcmc": 20, "district": 100, "share": 0.5}


def test_hyphen_fallback_never_turns_ranges_or_signs_into_other_numbers(tmp_path):
    pdf = _pdf(tmp_path / "n.pdf", ["utilisation rose to 15% this year"])
    assert not quote_on_page(pdf, 1, "utilisation rose to 1-5%")
    assert not quote_on_page(pdf, 1, "rose to -15%")
    words = _pdf(tmp_path / "w.pdf", ["three e-rickshaw fleets"])
    assert quote_on_page(words, 1, "e-rickshaw fleets")


def test_check_requires_every_quote_of_a_multi_quote_entry(tmp_path):
    pdf = _pdf(tmp_path / "t.pdf", ["Battery 25.6 kWh 32.2 kWh 21.3 kWh", "Range 120 km 120 km 154 km"])
    ev = tmp_path / "ev.yaml"
    ev.write_text(yaml.safe_dump([
        {"id": "both", "claim": "c", "file": str(pdf), "page": 1, "value": 0.138, "status": "match",
         "quotes": ["Battery 25.6 kWh 32.2 kWh 21.3 kWh", "kWh 21.3 kWh"]},
        {"id": "one_missing", "claim": "c", "file": str(pdf), "page": 1, "value": 0.138, "status": "match",
         "quotes": ["Battery 25.6 kWh 32.2 kWh 21.3 kWh", "Range 120 km 120 km 154 km"]},
    ]), encoding="utf-8")
    results = check(ev)
    assert [r["ok"] for r in results] == [True, False]
    assert "Range 120 km" in results[1]["reason"]


def test_check_recomputes_derived_entries(tmp_path, monkeypatch):
    import scripts.check_task25_evidence as m
    monkeypatch.setattr(m, "derived_values", lambda root: {"cab_share": 0.0644, "pilot_share": 0.5146})
    ev = tmp_path / "ev.yaml"
    ev.write_text(yaml.safe_dump([
        {"id": "cab", "claim": "c", "derived": "cab_share", "value": 0.0644, "status": "match"},
        {"id": "pilot", "claim": "c", "derived": "pilot_share", "value": 0.515, "status": "match"},
        {"id": "pilot_wrong", "claim": "c", "derived": "pilot_share", "value": 0.70, "status": "match"},
        {"id": "unknown", "claim": "c", "derived": "nope", "value": 1, "status": "match"},
    ]), encoding="utf-8")
    assert [r["ok"] for r in check(ev)] == [True, True, False, False]


def test_check_flags_missing_quote_and_bad_status(tmp_path):
    pdf = _pdf(tmp_path / "src.pdf", ["minimum 7.4 kW AC", "other page"])
    ev = tmp_path / "ev.yaml"
    ev.write_text(yaml.safe_dump([
        {"id": "ok", "claim": "c", "file": str(pdf), "page": 1, "quote": "7.4 kW AC", "value": 7.4, "status": "match"},
        {"id": "wrong_page", "claim": "c", "file": str(pdf), "page": 2, "quote": "7.4 kW AC", "value": 7.4,
         "status": "match"},
        {"id": "bad_status", "claim": "c", "file": str(pdf), "page": 1, "quote": "7.4 kW AC", "value": 7.4,
         "status": "maybe"},
        {"id": "assumed", "claim": "c", "value": 0.2, "status": "assumption"},
    ]), encoding="utf-8")
    results = check(ev)
    assert [r["ok"] for r in results] == [True, False, False, True]
    assert "page 2" in results[1]["reason"] and "status" in results[2]["reason"]
