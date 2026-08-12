"""Unit tests for fuzzy matching, scoring, and classification.

Covers true positives (real duplicates with realistic noise), true
negatives (similar-but-genuinely-different people -- the case that
matters most to get right, since a false positive silently merges two
real people), and near-miss/ambiguous pairs that should land in review
rather than being auto-merged or silently dropped. Never uses real
personal data, only synthetic fixtures.
"""
import pytest

from contact_dedup_tool.config import MatchConfig
from contact_dedup_tool.matching import (
    email_similarity,
    field_scores,
    composite_score,
    classify,
    generate_candidate_pairs,
    merge_records,
)

CONFIG = MatchConfig()


# ---------------------------------------------------------------------------
# email_similarity
# ---------------------------------------------------------------------------

def test_email_exact_match_scores_100():
    assert email_similarity("jsmith@co.com", "jsmith@co.com") == 100.0


def test_email_local_part_typo_scores_high():
    """The original motivating case: punctuation/initial differences in
    the local part shouldn't tank the score."""
    score = email_similarity("j.smith@co.com", "jsmith@co.com")
    assert score >= CONFIG.review_threshold


def test_email_different_domain_scores_zero_even_if_local_matches():
    """Domain is exact-match-only -- fuzzy-matching domains risks merging
    two different companies/people, a worse failure than missing a match."""
    assert email_similarity("jsmith@co.com", "jsmith@othercorp.com") == 0.0


# ---------------------------------------------------------------------------
# field_scores / composite_score -- missing fields
# ---------------------------------------------------------------------------

def test_field_scores_excludes_fields_missing_on_either_side():
    a = {"name": "Jon Smith", "email": "", "phone": "5551234567"}
    b = {"name": "Jon Smith", "email": "jsmith@co.com", "phone": "5551234567"}
    scores = field_scores(a, b)
    assert "email" not in scores
    assert "name" in scores and "phone" in scores


def test_composite_score_redistributes_weight_when_field_missing():
    """A record missing phone should still be able to score highly on
    name + email alone, with phone's weight redistributed rather than
    counted as a failed match."""
    a = {"name": "Jon Smith", "email": "jsmith@co.com", "phone": ""}
    b = {"name": "Jon Smith", "email": "jsmith@co.com", "phone": "5551234567"}
    result = composite_score(a, b, CONFIG)
    assert result["phone_score"] is None
    assert result["composite_score"] >= CONFIG.auto_merge_threshold


def test_composite_score_is_zero_when_no_fields_present_on_both_sides():
    a = {"name": "Jon Smith", "email": "", "phone": ""}
    b = {"name": "", "email": "jsmith@co.com", "phone": "5551234567"}
    result = composite_score(a, b, CONFIG)
    assert result["composite_score"] == 0.0
    assert result["matched_fields"] == []


# ---------------------------------------------------------------------------
# classify -- threshold boundaries
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("score,expected", [
    (100.0, "auto_merge"),
    (90.0, "auto_merge"),
    (89.9, "review"),
    (70.0, "review"),
    (69.9, "no_match"),
    (0.0, "no_match"),
])
def test_classify_thresholds(score, expected):
    assert classify(score, CONFIG) == expected


# ---------------------------------------------------------------------------
# End-to-end true positives / true negatives / near-misses
# ---------------------------------------------------------------------------

def test_true_positive_name_variation_and_phone_formatting():
    """Same person: nickname-style name variation + differently
    formatted phone number, exact email."""
    a = {"name": "Jon Smith", "email": "jsmith@co.com", "phone": "(555) 123-4567"}
    b = {"name": "Jonathan Smith", "email": "jsmith@co.com", "phone": "555-123-4567"}
    result = composite_score(a, b, CONFIG)
    assert classify(result["composite_score"], CONFIG) == "auto_merge"


def test_true_positive_email_typo_with_matching_name_and_phone():
    a = {"name": "Jon Smith", "email": "j.smith@co.com", "phone": "555-123-4567"}
    b = {"name": "Jon Smith", "email": "jsmith@co.com", "phone": "5551234567"}
    result = composite_score(a, b, CONFIG)
    assert classify(result["composite_score"], CONFIG) == "auto_merge"


def test_true_negative_similar_name_different_contact_info():
    """Two genuinely different people who happen to share a common name.
    This is the case that matters most: a false positive here silently
    merges two real, distinct people."""
    a = {"name": "John Smith", "email": "john.smith@acme.com", "phone": "555-111-2222"}
    b = {"name": "John Smith", "email": "jsmith@othercorp.com", "phone": "555-999-8888"}
    result = composite_score(a, b, CONFIG)
    assert classify(result["composite_score"], CONFIG) == "no_match"


def test_true_negative_similar_email_different_person():
    a = {"name": "Alice Johnson", "email": "ajohnson@co.com", "phone": "555-111-2222"}
    b = {"name": "Aaron Johnson", "email": "ajohnson2@co.com", "phone": "555-333-4444"}
    result = composite_score(a, b, CONFIG)
    assert classify(result["composite_score"], CONFIG) == "no_match"


def test_near_miss_lands_in_review_not_auto_merge_or_no_match():
    """Phone matches exactly and email/name are both partially similar
    but not exact -- genuinely ambiguous, should be flagged for a human
    rather than decided automatically."""
    a = {"name": "Pat Lee", "email": "patlee@co.com", "phone": "555-123-4567"}
    b = {"name": "Patrick Leeman", "email": "patl@co.com", "phone": "555-123-4567"}
    result = composite_score(a, b, CONFIG)
    assert classify(result["composite_score"], CONFIG) == "review"
    assert "phone" in result["matched_fields"] and "email" in result["matched_fields"]


# ---------------------------------------------------------------------------
# generate_candidate_pairs
# ---------------------------------------------------------------------------

def test_generate_candidate_pairs_count():
    records = [{"name": f"Person {i}"} for i in range(4)]
    pairs = list(generate_candidate_pairs(records))
    assert len(pairs) == 6  # 4 choose 2


def test_generate_candidate_pairs_no_self_pairs():
    records = [{"name": "A"}, {"name": "B"}]
    pairs = list(generate_candidate_pairs(records))
    assert all(a is not b for a, b in pairs)


# ---------------------------------------------------------------------------
# merge_records
# ---------------------------------------------------------------------------

def test_merge_records_picks_more_complete_record():
    a = {"name": "Jon Smith", "email": "jsmith@co.com", "phone": ""}
    b = {"name": "Jon Smith", "email": "jsmith@co.com", "phone": "5551234567"}
    assert merge_records(a, b) is b


def test_merge_records_ties_break_to_first_seen():
    a = {"name": "Jon Smith", "email": "jsmith@co.com", "phone": "5551234567"}
    b = {"name": "Jon Smith", "email": "jsmith@co.com", "phone": "5551234567"}
    assert merge_records(a, b) is a
