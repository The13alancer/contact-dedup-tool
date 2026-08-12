# Contact/Customer Record Deduplication Tool

Detects likely-duplicate contact or customer records across a messy CSV export — fuzzy-matching on name, email, and phone — and produces a deduplicated CSV plus a separate review CSV for anything too ambiguous to merge automatically.

## The problem

Contact and customer records pile up across spreadsheets, CRM exports, and signup forms without a shared ID: "Jon Smith" vs. "Jonathan Smith," `j.smith@co.com` vs `jsmith@co.com`, phone numbers with and without formatting. Reviewing and merging these by hand is slow and error-prone at any real scale.

This is a recurring, well-documented pain point — see the [sustained, 10+ page thread on Zoho's own support forum](https://help.zoho.com/portal/en/community/topic/contacts-questions-forum-merge-remove-duplicates-and-remove-all-feature-request) about removing duplicate contacts, and the fact that both Apollo.io and GoHighLevel built dedicated "detect and merge duplicates" features directly into their paid CRM platforms.

Deduplication tooling exists, but only bundled inside a paid CRM as a feature of the whole product. There's no standalone option for someone who just has a messy CSV export and no CRM subscription — or who wants to dedupe *before* importing into one.

## What it does

- Reads a contacts CSV (`name`, `email`, `phone` columns, matched case-insensitively; other columns pass through untouched).
- Fuzzy-matches every candidate pair of records on name, email, and phone, using [rapidfuzz](https://github.com/rapidfuzz/RapidFuzz).
- Computes a weighted composite confidence score per pair (email weighted highest as the most reliable identifier, then phone, then name) — never a binary yes/no.
- High-confidence pairs (score ≥ 90 by default) are auto-merged, including transitive clusters (A duplicates B, B duplicates C → all three merge into one record).
- Ambiguous pairs (score 70–89 by default) are **not** merged or dropped — they're written to a review CSV with the full reasoning: which fields matched and their individual scores.
- True negatives (similar-but-genuinely-different people) are left alone entirely.
- Thresholds are configurable via CLI flags.

**Not in scope for this MVP:** live CRM API integration (Salesforce, HubSpot, etc. — CSV in/out only), a web UI, merging two separate source files at once, hosting, accounts, or billing.

**Known limitation:** candidate-pair generation is naive O(n²) — fine at the scale of a spreadsheet export or sample dataset, but would need a blocking strategy (e.g., grouping by phone last-4 or email domain before comparing) to scale to a large database.

## Installation

```bash
git clone <this-repo>
cd contact-dedup-tool
pip install -r requirements.txt
```

## Usage

```bash
python -m contact_dedup_tool.cli samples/sample_contacts_messy.csv deduped.csv
```

This writes `deduped.csv` (the deduplicated records) and `deduped.review.csv` (ambiguous pairs, alongside `deduped.csv` by default).

Override thresholds or the review file location:

```bash
python -m contact_dedup_tool.cli input.csv output.csv \
  --auto-merge-threshold 92 \
  --review-threshold 65 \
  --review-output flagged_for_review.csv
```

## Example

Input (`samples/sample_contacts_messy.csv`, 16 records — truncated):

```
name,email,phone,company
Jon Smith,jsmith@acmeco.com,555-123-4567,Acme Co
Jonathan Smith,jsmith@acmeco.com,(555) 123-4567,
...
Pat Lee,patlee@brightpath.org,555-987-6543,BrightPath
Patrick Leeman,patl@brightpath.org,555-987-6543,BrightPath
...
John Smith,john.smith@acmeco.com,555-111-2222,Acme Co
John Smith,jsmith99@othercorp.com,555-999-8888,OtherCorp
```

Running the tool: 16 records in, 12 out — 4 records absorbed into auto-merged duplicates, 1 pair flagged for review, the rest (including two genuinely different "John Smith"s) left untouched.

```
Read 16 record(s) from samples/sample_contacts_messy.csv
Wrote 12 record(s) to deduped.csv (4 auto-merged)
Wrote 1 ambiguous pair(s) for review to deduped.review.csv
```

`deduped.review.csv`:

```
record_id_1,record_id_2,name_1,name_2,...,name_score,email_score,phone_score,composite_score,matched_fields
7,8,Pat Lee,Patrick Leeman,...,66.7,80.0,100.0,83.33,"email,phone"
```

Pat Lee and Patrick Leeman share an exact phone number and a similar email, but the name match alone isn't strong enough to be certain — exactly the kind of pair that should go to a human rather than being merged or dropped silently. Meanwhile the two "John Smith" records, despite the identical name, have completely different emails and phone numbers and correctly stay as two separate people.

## Running tests

```bash
pytest -v
```

Covers normalization rules, per-field similarity scoring, weight redistribution when a field is missing, classification thresholds, true positives (name variations, email typos, phone formatting differences), true negatives (similar-but-different people — the case that matters most, since a false positive here silently merges two real people), near-miss/ambiguous pairs, transitive auto-merge clustering, CSV I/O, and full end-to-end CLI runs. All against synthetic data — no real personal contact data used anywhere in development.

## Project summary

Built a fuzzy-matching contact/customer deduplication CLI tool that scores candidate duplicate pairs by weighted name/email/phone similarity, auto-merges high-confidence matches (including transitive clusters), and routes ambiguous pairs to a reviewable CSV with full match reasoning — reducing a sample messy export by 25% with zero false-positive merges across the test suite's true-negative cases.
