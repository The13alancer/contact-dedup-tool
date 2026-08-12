"""Unit tests for field normalization."""
import pytest

from contact_dedup_tool.normalize import normalize_name, normalize_email, normalize_phone


@pytest.mark.parametrize("raw,expected", [
    ("Jon Smith", "jon smith"),
    ("  Jon   Smith  ", "jon smith"),
    ("Dr. Jon Smith", "jon smith"),
    ("Jon Smith Jr.", "jon smith"),
    ("MR JON SMITH", "jon smith"),
    ("", ""),
])
def test_normalize_name(raw, expected):
    assert normalize_name(raw) == expected


@pytest.mark.parametrize("raw,expected", [
    ("Jon.Smith@Co.com", "jon.smith@co.com"),
    ("  jsmith@co.com  ", "jsmith@co.com"),
    ("", ""),
])
def test_normalize_email(raw, expected):
    assert normalize_email(raw) == expected


def test_normalize_email_does_not_strip_dots():
    """Deliberate: Gmail-style dot-stripping is too aggressive for a
    general-purpose tool and risks merging unrelated people."""
    assert normalize_email("j.smith@co.com") == "j.smith@co.com"


@pytest.mark.parametrize("raw,expected", [
    ("(555) 123-4567", "5551234567"),
    ("555-123-4567", "5551234567"),
    ("555.123.4567", "5551234567"),
    ("+1 555 123 4567", "5551234567"),
    ("15551234567", "5551234567"),
    ("", ""),
])
def test_normalize_phone(raw, expected):
    assert normalize_phone(raw) == expected
