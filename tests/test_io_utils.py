"""Unit tests for CSV I/O: header matching, required-column validation,
extra-column passthrough, and review CSV structure."""
import csv

import pytest

from contact_dedup_tool.io_utils import load_contacts, write_deduped_csv, write_review_csv


def _write_csv(path, fieldnames, rows):
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def _read_csv(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def test_load_contacts_matches_headers_case_insensitively(tmp_path):
    csv_path = tmp_path / "in.csv"
    _write_csv(csv_path, ["Name", "EMAIL", "Phone"], [
        {"Name": "Jon Smith", "EMAIL": "jsmith@co.com", "Phone": "5551234567"},
    ])
    records = load_contacts(csv_path)
    assert records[0]["name"] == "Jon Smith"
    assert records[0]["email"] == "jsmith@co.com"
    assert records[0]["phone"] == "5551234567"


def test_load_contacts_assigns_sequential_ids(tmp_path):
    csv_path = tmp_path / "in.csv"
    _write_csv(csv_path, ["name", "email", "phone"], [
        {"name": "A", "email": "a@co.com", "phone": "1111111111"},
        {"name": "B", "email": "b@co.com", "phone": "2222222222"},
    ])
    records = load_contacts(csv_path)
    assert [r["id"] for r in records] == [1, 2]


def test_load_contacts_preserves_extra_columns(tmp_path):
    csv_path = tmp_path / "in.csv"
    _write_csv(csv_path, ["name", "email", "phone", "company"], [
        {"name": "A", "email": "a@co.com", "phone": "1111111111", "company": "Acme"},
    ])
    records = load_contacts(csv_path)
    assert records[0]["company"] == "Acme"


def test_load_contacts_raises_on_missing_required_column(tmp_path):
    csv_path = tmp_path / "in.csv"
    _write_csv(csv_path, ["name", "phone"], [{"name": "A", "phone": "1111111111"}])
    with pytest.raises(ValueError, match="email"):
        load_contacts(csv_path)


def test_write_deduped_csv_orders_columns_id_name_email_phone_first(tmp_path):
    out_path = tmp_path / "out.csv"
    records = [
        {"id": 1, "name": "A", "email": "a@co.com", "phone": "1111111111", "company": "Acme"},
    ]
    write_deduped_csv(records, out_path)
    rows = _read_csv(out_path)
    assert list(rows[0].keys())[:4] == ["id", "name", "email", "phone"]
    assert rows[0]["company"] == "Acme"


def test_write_review_csv_writes_header_even_with_no_rows(tmp_path):
    out_path = tmp_path / "review.csv"
    write_review_csv([], out_path)
    rows = _read_csv(out_path)
    assert rows == []
    assert out_path.read_text().strip() != ""  # header line is present
