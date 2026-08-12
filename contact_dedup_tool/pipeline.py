"""End-to-end dedup orchestration: pairwise-match all records, cluster
auto-merge pairs via union-find, collect ambiguous pairs for review.

Kept separate from matching.py (pure scoring functions) and io_utils.py
(pure CSV I/O) so each piece is independently testable.
"""
from itertools import combinations

from contact_dedup_tool.config import MatchConfig, DEFAULT_CONFIG
from contact_dedup_tool.matching import composite_score, classify, merge_records


class _UnionFind:
    """Minimal disjoint-set for clustering transitively auto-merged
    records (A-B auto_merge, B-C auto_merge => A,B,C are one cluster)."""

    def __init__(self, n: int):
        self.parent = list(range(n))

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra


def dedupe_records(records: list[dict], config: MatchConfig = DEFAULT_CONFIG) -> tuple[list[dict], list[dict]]:
    """Run pairwise matching over records, auto-merge high-confidence
    clusters, and collect ambiguous pairs for human review.

    Returns (deduped_records, review_rows). Records involved in a
    review-flagged pair are NOT removed from deduped_records -- only
    auto_merge clusters are collapsed. This matches the MVP requirement
    that ambiguous matches are never silently auto-merged or dropped.

    Naive O(n^2) pairwise comparison -- fine at sample-data scale. See
    matching.generate_candidate_pairs docstring for the scaling caveat.
    """
    n = len(records)
    uf = _UnionFind(n)
    review_rows = []

    for i, j in combinations(range(n), 2):
        result = composite_score(records[i], records[j], config)
        outcome = classify(result["composite_score"], config)

        if outcome == "auto_merge":
            uf.union(i, j)
        elif outcome == "review":
            review_rows.append(_build_review_row(i, j, records[i], records[j], result))

    clusters: dict[int, list[int]] = {}
    for idx in range(n):
        root = uf.find(idx)
        clusters.setdefault(root, []).append(idx)

    deduped_records = []
    for indices in clusters.values():
        merged = records[indices[0]]
        for idx in indices[1:]:
            merged = merge_records(merged, records[idx])
        deduped_records.append(merged)

    return deduped_records, review_rows


def _build_review_row(i: int, j: int, record_a: dict, record_b: dict, result: dict) -> dict:
    return {
        "record_id_1": record_a.get("id", i),
        "record_id_2": record_b.get("id", j),
        "name_1": record_a.get("name", ""),
        "name_2": record_b.get("name", ""),
        "email_1": record_a.get("email", ""),
        "email_2": record_b.get("email", ""),
        "phone_1": record_a.get("phone", ""),
        "phone_2": record_b.get("phone", ""),
        "name_score": result["name_score"],
        "email_score": result["email_score"],
        "phone_score": result["phone_score"],
        "composite_score": result["composite_score"],
        "matched_fields": ",".join(result["matched_fields"]),
    }
