"""Command-line entry point for the contact/customer dedup tool."""
import argparse
import sys
from pathlib import Path

from contact_dedup_tool.config import MatchConfig
from contact_dedup_tool.io_utils import load_contacts, write_deduped_csv, write_review_csv
from contact_dedup_tool.pipeline import dedupe_records


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Detect and merge likely-duplicate contact/customer records in a CSV."
    )
    parser.add_argument("input", type=Path, help="Path to the messy contacts CSV")
    parser.add_argument("output", type=Path, help="Path to write the deduplicated CSV")
    parser.add_argument(
        "--review-output",
        type=Path,
        default=None,
        help="Path to write ambiguous/review-flagged pairs (default: <output>.review.csv)",
    )
    parser.add_argument(
        "--auto-merge-threshold", type=float, default=90.0,
        help="Composite score (0-100) at or above which a pair is auto-merged (default: 90)",
    )
    parser.add_argument(
        "--review-threshold", type=float, default=70.0,
        help="Composite score (0-100) at or above which a pair is flagged for review (default: 70)",
    )
    args = parser.parse_args()

    if not args.input.exists():
        sys.exit(f"Input file not found: {args.input}")

    if args.review_threshold > args.auto_merge_threshold:
        sys.exit("--review-threshold cannot be greater than --auto-merge-threshold")

    review_output = args.review_output or args.output.with_name(
        args.output.stem + ".review" + args.output.suffix
    )

    config = MatchConfig(
        auto_merge_threshold=args.auto_merge_threshold,
        review_threshold=args.review_threshold,
    )

    try:
        records = load_contacts(args.input)
    except ValueError as e:
        sys.exit(str(e))

    deduped_records, review_rows = dedupe_records(records, config)

    write_deduped_csv(deduped_records, args.output)
    write_review_csv(review_rows, review_output)

    merged_count = len(records) - len(deduped_records)
    print(f"Read {len(records)} record(s) from {args.input}")
    print(f"Wrote {len(deduped_records)} record(s) to {args.output} ({merged_count} auto-merged)")
    print(f"Wrote {len(review_rows)} ambiguous pair(s) for review to {review_output}")


if __name__ == "__main__":
    main()
