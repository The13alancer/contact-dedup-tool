"""Core fuzzy-matching and scoring logic.

Records are plain dicts with at least "name", "email", "phone" keys (other
columns from the source CSV are preserved untouched by io_utils and just
pass through here). Matching only ever looks at these three fields.
"""
from itertools import combinations
from typing import Iterator

from rapidfuzz import fuzz

from contact_dedup_tool.config import MatchConfig, DEFAULT_CONFIG
from contact_dedup_tool.normalize import normalize_name, normalize_email, normalize_phone

# A per-field score at or above this counts as "this field matched" for the
# human-readable reasoning shown in the review CSV (separate from the
# weighted composite score used for classification).
FIELD_MATCH_THRESHOLD = 80.0


def email_similarity(email_a: str, email_b: str) -> float:
    """Fuzzy-match the local part, exact-match the domain.

    Domain is kept strict (exact match only) because a fuzzy domain match
    risks matching two different companies/people who happen to have
    similar domains -- a much worse false positive than a slightly noisy
    local part. Local part is fuzzy-scored to catch formatting noise like
    "j.smith" vs "jsmith" (the original motivating case: emails differing
    by punctuation/initials shouldn't tank the whole match on their own).
    """
    local_a, _, domain_a = email_a.partition("@")
    local_b, _, domain_b = email_b.partition("@")
    if domain_a != domain_b:
        return 0.0
    if local_a == local_b:
        return 100.0
    return float(fuzz.ratio(local_a, local_b))


def field_scores(record_a: dict, record_b: dict) -> dict:
    """Return per-field similarity scores (0-100) for fields present on
    both records. A field absent (empty/missing) on either side is left
    out of the result entirely -- callers redistribute weight accordingly.
    """
    scores = {}

    name_a, name_b = normalize_name(record_a.get("name", "")), normalize_name(record_b.get("name", ""))
    if name_a and name_b:
        scores["name"] = float(fuzz.token_sort_ratio(name_a, name_b))

    email_a, email_b = normalize_email(record_a.get("email", "")), normalize_email(record_b.get("email", ""))
    if email_a and email_b:
        scores["email"] = email_similarity(email_a, email_b)

    phone_a, phone_b = normalize_phone(record_a.get("phone", "")), normalize_phone(record_b.get("phone", ""))
    if phone_a and phone_b:
        scores["phone"] = 100.0 if phone_a == phone_b else 0.0

    return scores


def composite_score(record_a: dict, record_b: dict, config: MatchConfig = DEFAULT_CONFIG) -> dict:
    """Compute the weighted composite score for a candidate pair.

    Returns a dict with per-field scores, the composite score, and the
    list of fields that individually matched (>= FIELD_MATCH_THRESHOLD) --
    this is the "reasoning" written to the review CSV.

    If a field is missing on either side, its configured weight is
    redistributed proportionally across the fields that ARE present. If
    no fields are present on both sides, composite is 0.
    """
    scores = field_scores(record_a, record_b)

    weights = {"name": config.weight_name, "email": config.weight_email, "phone": config.weight_phone}
    present_weight = sum(weights[f] for f in scores)

    if present_weight == 0:
        composite = 0.0
    else:
        composite = sum(weights[f] / present_weight * scores[f] for f in scores)

    matched_fields = [f for f, s in scores.items() if s >= FIELD_MATCH_THRESHOLD]

    return {
        "name_score": scores.get("name"),
        "email_score": scores.get("email"),
        "phone_score": scores.get("phone"),
        "composite_score": round(composite, 2),
        "matched_fields": matched_fields,
    }


def classify(composite: float, config: MatchConfig = DEFAULT_CONFIG) -> str:
    """Classify a composite score into "auto_merge", "review", or "no_match"."""
    if composite >= config.auto_merge_threshold:
        return "auto_merge"
    if composite >= config.review_threshold:
        return "review"
    return "no_match"


def generate_candidate_pairs(records: list[dict]) -> Iterator[tuple[dict, dict]]:
    """Yield every unique pair of records for comparison.

    Naive O(n^2) -- fine at portfolio/sample-data scale. At real scale this
    needs blocking (e.g. group by phone last-4 or email domain first, only
    compare within a block) to avoid the full cross join; documented as a
    known limitation rather than built for the MVP.
    """
    return combinations(records, 2)


def merge_records(record_a: dict, record_b: dict) -> dict:
    """Pick which of the two records to keep for the deduplicated output.

    Keeps whichever record has more non-empty fields (more complete);
    ties go to record_a (first-seen, since generate_candidate_pairs
    preserves input order). This is a whole-record choice, not a
    field-by-field merge -- e.g. if A is missing phone but B is missing
    email, one of those values is lost. A field-level fill-in-the-gaps
    merge would avoid that and is a reasonable future enhancement, but
    was left out of MVP scope to keep merge behavior simple to reason
    about and test.
    """
    non_empty_a = sum(1 for v in record_a.values() if v)
    non_empty_b = sum(1 for v in record_b.values() if v)
    return record_a if non_empty_a >= non_empty_b else record_b
