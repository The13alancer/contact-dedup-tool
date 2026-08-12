"""CSV read/write helpers.

Input CSV must contain "name", "email", and "phone" columns (matched
case-insensitively); any other columns pass through untouched and are
preserved into the deduplicated output. This is a documented MVP
constraint -- no header-synonym mapping (e.g. "Full Name" -> "name").
"""
import csv
from pathlib import Path

REQUIRED_COLUMNS = ("name", "email", "phone")

REVIEW_FIELDNAMES = [
    "record_id_1", "record_id_2",
    "name_1", "name_2",
    "email_1", "email_2",
    "phone_1", "phone_2",
    "name_score", "email_score", "phone_score",
    "composite_score", "matched_fields",
]


def load_contacts(path: Path) -> list[dict]:
    """Read a contacts CSV into a list of record dicts.

    Each record gets an "id" (1-based row number in the source file, for
    traceability in the review CSV) plus lowercased "name"/"email"/"phone"
    keys and any other original columns (also lowercased, values passed
    through untouched).
    """
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames or []
        header_map = {h.lower().strip(): h for h in fieldnames}

        missing = [c for c in REQUIRED_COLUMNS if c not in header_map]
        if missing:
            raise ValueError(
                f"Input CSV is missing required column(s): {', '.join(missing)} "
                f"(column names are matched case-insensitively)"
            )

        records = []
        for row_num, row in enumerate(reader, start=1):
            record = {"id": row_num}
            for col in REQUIRED_COLUMNS:
                record[col] = (row.get(header_map[col]) or "").strip()
            for h in fieldnames:
                key = h.lower().strip()
                if key not in REQUIRED_COLUMNS:
                    record[key] = (row.get(h) or "").strip()
            records.append(record)

    return records


def write_deduped_csv(records: list[dict], path: Path) -> None:
    """Write the deduplicated records. Column order: id, name, email,
    phone, then any other columns (alphabetical) collected across all
    records -- different records may carry different extra columns."""
    fieldnames = ["id", "name", "email", "phone"]
    extra_cols = sorted({k for r in records for k in r} - set(fieldnames))
    fieldnames += extra_cols

    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for record in records:
            writer.writerow({col: record.get(col, "") for col in fieldnames})


def write_review_csv(rows: list[dict], path: Path) -> None:
    """Write ambiguous/review-flagged pairs with match reasoning. Always
    writes a header, even with zero rows, so the file's presence/emptiness
    is itself meaningful (no review needed vs. tool didn't run)."""
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=REVIEW_FIELDNAMES)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
