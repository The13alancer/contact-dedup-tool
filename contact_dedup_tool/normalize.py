"""Field normalization helpers.

Kept separate from matching.py so normalization rules are independently
testable and reusable (e.g. if I/O needs to normalize before display).
"""
import re

_TITLE_SUFFIX_RE = re.compile(
    r"\b(mr|mrs|ms|dr|prof|jr|sr|ii|iii|iv)\b", re.IGNORECASE
)
_PUNCT_RE = re.compile(r"[.,]")
_WHITESPACE_RE = re.compile(r"\s+")
_NON_DIGIT_RE = re.compile(r"\D")


def normalize_name(name: str) -> str:
    """Lowercase, strip titles/suffixes, collapse whitespace.

    Punctuation (periods/commas) is stripped before title/suffix removal
    so "Dr." and "Jr." don't leave a stray "." behind once the word is
    removed. Hyphens and apostrophes are left alone -- stripping those
    would break legitimate names like "Mary-Jane" or "O'Brien".
    """
    if not name:
        return ""
    cleaned = _PUNCT_RE.sub(" ", name.lower())
    cleaned = _TITLE_SUFFIX_RE.sub("", cleaned)
    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip()
    return cleaned


def normalize_email(email: str) -> str:
    """Lowercase and trim. Deliberately does not strip Gmail-style dots
    (too aggressive for a general-purpose tool, risks false positives)."""
    if not email:
        return ""
    return email.strip().lower()


def normalize_phone(phone: str) -> str:
    """Strip to digits only, keep last 10 (drops country code / formatting noise)."""
    if not phone:
        return ""
    digits = _NON_DIGIT_RE.sub("", phone)
    return digits[-10:] if len(digits) >= 10 else digits
