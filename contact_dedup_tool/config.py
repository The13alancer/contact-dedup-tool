"""Default configuration for matching weights and thresholds.

All values here are overridable via CLI flags in cli.py.
"""
from dataclasses import dataclass


@dataclass
class MatchConfig:
    # Field weights for the composite confidence score. Must sum to 1.0;
    # if a field is missing on either record, its weight is redistributed
    # across the remaining present fields (see matching.composite_score).
    weight_email: float = 0.5
    weight_phone: float = 0.3
    weight_name: float = 0.2

    # Composite score thresholds (0-100 scale).
    auto_merge_threshold: float = 90.0
    review_threshold: float = 70.0  # scores below this are not written anywhere


DEFAULT_CONFIG = MatchConfig()
