"""End-to-end CLI tests: full pipeline from an input CSV on disk to the
deduplicated output CSV and review CSV, plus CLI-level error handling.
"""
import csv

import pytest

from contact_dedup_tool.cli import main

FIELDNAMES = ["name", "email", "phone", "company"]


def _write_csv(path, rows):
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        for row in rows:
            writer.writerow({col: row.get(col, "") for col in FIELDNAMES})


def _read_csv(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def test_end_to_end_auto_merge_review_and_untouched(tmp_path, monkeypatch):
    input_csv = tmp_path / "contacts.csv"
    output_csv = tmp_path / "deduped.csv"
    _write_csv(input_csv, [
        {"name": "Jon Smith", "email": "jsmith@co.com", "phone": "555-123-4567", "company": "Acme"},
        {"name": "Jonathan Smith", "email": "jsmith@co.com", "phone": "(555) 123-4567"},
        {"name": "Pat Lee", "email": "patlee@co.com", "phone": "555-987-6543", "company": "Beta"},
        {"name": "Patrick Leeman", "email": "patl@co.com", "phone": "555-987-6543", "company": "Beta"},
        {"name": "Alice Johnson", "email": "ajohnson@co.com", "phone": "555-222-3333", "company": "Gamma"},
    ])

    monkeypatch.setattr("sys.argv", ["cli.py", str(input_csv), str(output_csv)])
    main()

    deduped_rows = _read_csv(output_csv)
    review_rows = _read_csv(tmp_path / "deduped.review.csv")

    assert len(deduped_rows) == 4  # 5 in, 1 pair auto-merged
    assert len(review_rows) == 1
    names = {r["name"] for r in deduped_rows}
    assert "Alice Johnson" in names
    assert "Pat Lee" in names and "Patrick Leeman" in names  # review pair, both survive


def test_missing_input_file_exits_with_message(tmp_path, monkeypatch, capsys):
    output_csv = tmp_path / "out.csv"
    monkeypatch.setattr("sys.argv", ["cli.py", str(tmp_path / "nope.csv"), str(output_csv)])
    with pytest.raises(SystemExit) as exc_info:
        main()
    assert "not found" in str(exc_info.value)


def test_missing_required_column_exits_with_message(tmp_path, monkeypatch):
    input_csv = tmp_path / "bad.csv"
    with open(input_csv, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["name", "phone"])
        writer.writeheader()
        writer.writerow({"name": "A", "phone": "5551234567"})

    monkeypatch.setattr("sys.argv", ["cli.py", str(input_csv), str(tmp_path / "out.csv")])
    with pytest.raises(SystemExit) as exc_info:
        main()
    assert "email" in str(exc_info.value)


def test_review_threshold_greater_than_auto_merge_threshold_rejected(tmp_path, monkeypatch):
    input_csv = tmp_path / "contacts.csv"
    _write_csv(input_csv, [{"name": "A", "email": "a@co.com", "phone": "5551234567"}])

    monkeypatch.setattr("sys.argv", [
        "cli.py", str(input_csv), str(tmp_path / "out.csv"),
        "--review-threshold", "95", "--auto-merge-threshold", "90",
    ])
    with pytest.raises(SystemExit):
        main()


def test_custom_review_output_path(tmp_path, monkeypatch):
    input_csv = tmp_path / "contacts.csv"
    output_csv = tmp_path / "deduped.csv"
    review_csv = tmp_path / "custom_review.csv"
    _write_csv(input_csv, [{"name": "A", "email": "a@co.com", "phone": "5551234567"}])

    monkeypatch.setattr("sys.argv", [
        "cli.py", str(input_csv), str(output_csv), "--review-output", str(review_csv),
    ])
    main()
    assert review_csv.exists()
