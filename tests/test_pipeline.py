"""Unit tests for the dedupe_records orchestration: clustering auto-merge
pairs (including transitive chains), leaving review pairs un-merged, and
picking the most complete record within a cluster.
"""
from contact_dedup_tool.config import MatchConfig
from contact_dedup_tool.pipeline import dedupe_records

CONFIG = MatchConfig()


def test_two_obvious_duplicates_collapse_to_one_record():
    records = [
        {"id": 1, "name": "Jon Smith", "email": "jsmith@co.com", "phone": "5551234567"},
        {"id": 2, "name": "Jonathan Smith", "email": "jsmith@co.com", "phone": "5551234567"},
    ]
    deduped, review = dedupe_records(records, CONFIG)
    assert len(deduped) == 1
    assert review == []


def test_transitive_auto_merge_chain_collapses_to_one_cluster():
    """A duplicates B, B duplicates C -- all three should end up as a
    single merged record, not two separate pairs."""
    records = [
        {"id": 1, "name": "Jon Smith", "email": "jsmith@co.com", "phone": "5551234567"},
        {"id": 2, "name": "Jonathan Smith", "email": "jsmith@co.com", "phone": "5551234567"},
        {"id": 3, "name": "J. Smith", "email": "jsmith@co.com", "phone": "5551234567"},
    ]
    deduped, review = dedupe_records(records, CONFIG)
    assert len(deduped) == 1


def test_review_pairs_are_not_merged_and_both_records_survive():
    records = [
        {"id": 1, "name": "Pat Lee", "email": "patlee@co.com", "phone": "5559876543"},
        {"id": 2, "name": "Patrick Leeman", "email": "patl@co.com", "phone": "5559876543"},
    ]
    deduped, review = dedupe_records(records, CONFIG)
    assert len(deduped) == 2
    assert len(review) == 1
    assert review[0]["record_id_1"] == 1 and review[0]["record_id_2"] == 2


def test_true_negatives_are_neither_merged_nor_flagged():
    records = [
        {"id": 1, "name": "John Smith", "email": "john.smith@acme.com", "phone": "5551112222"},
        {"id": 2, "name": "Alice Johnson", "email": "ajohnson@co.com", "phone": "5553334444"},
    ]
    deduped, review = dedupe_records(records, CONFIG)
    assert len(deduped) == 2
    assert review == []


def test_merge_within_cluster_prefers_more_complete_record():
    records = [
        {"id": 1, "name": "Jon Smith", "email": "jsmith@co.com", "phone": ""},
        {"id": 2, "name": "Jonathan Smith", "email": "jsmith@co.com", "phone": "5551234567"},
    ]
    deduped, _ = dedupe_records(records, CONFIG)
    assert len(deduped) == 1
    assert deduped[0]["phone"] == "5551234567"


def test_empty_input_returns_empty_output():
    deduped, review = dedupe_records([], CONFIG)
    assert deduped == []
    assert review == []


def test_single_record_passes_through_unchanged():
    records = [{"id": 1, "name": "Solo Person", "email": "solo@co.com", "phone": "5550001111"}]
    deduped, review = dedupe_records(records, CONFIG)
    assert deduped == records
    assert review == []
