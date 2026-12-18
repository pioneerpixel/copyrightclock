"""Tests for tools/rules.py: the US term rule lines per calendar year."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

from rules import rules_for


def test_2027():
    assert rules_for(2027) == [
        ("2027-01-01", "US works published in 1931"),
        ("2027-01-01", "Sound recordings published in 1926"),
    ]


def test_2047():
    assert rules_for(2047) == [
        ("2047-01-01", "US works published in 1951"),
        ("2047-01-01", "Sound recordings published in 1946"),
    ]


def test_2048_only_line_1():
    assert rules_for(2048) == [("2048-01-01", "US works published in 1952")]


def test_2049():
    assert rules_for(2049) == [
        ("2049-01-01", "US works published in 1953"),
        (
            "2049-01-01",
            "Works created in 1978 or later by authors who died in 1978",
        ),
    ]


def test_2058():
    assert rules_for(2058) == [
        ("2058-01-01", "US works published in 1962"),
        (
            "2058-01-01",
            "Works created in 1978 or later by authors who died in 1987",
        ),
        ("2058-01-01", "Sound recordings published in 1947"),
    ]


def test_2067():
    assert rules_for(2067) == [
        ("2067-01-01", "US works published in 1971"),
        (
            "2067-01-01",
            "Works created in 1978 or later by authors who died in 1996",
        ),
        ("2067-01-01", "Sound recordings published in 1956"),
        (
            "2067-02-15",
            "Protection ends February 15, 2067 for all other sound "
            "recordings fixed before February 15, 1972",
        ),
    ]


def test_2068():
    assert rules_for(2068) == [
        ("2068-01-01", "US works published in 1972"),
        (
            "2068-01-01",
            "Works created in 1978 or later by authors who died in 1997",
        ),
    ]


def test_2073():
    assert rules_for(2073) == [
        ("2073-01-01", "US works published in 1977"),
        (
            "2073-01-01",
            "Works created in 1978 or later by authors who died in 2002",
        ),
    ]


def test_2074():
    assert rules_for(2074) == [
        (
            "2074-01-01",
            "Works made for hire, and anonymous or pseudonymous works, "
            "published in 1978 (or 120 years after creation, if sooner)",
        ),
        (
            "2074-01-01",
            "Works created in 1978 or later by authors who died in 2003",
        ),
    ]


def test_2126():
    assert rules_for(2126) == [
        (
            "2126-01-01",
            "Works made for hire, and anonymous or pseudonymous works, "
            "published in 2030 (or 120 years after creation, if sooner)",
        ),
        (
            "2126-01-01",
            "Works created in 1978 or later by authors who died in 2055",
        ),
    ]


def test_2026_raises_value_error():
    try:
        rules_for(2026)
    except ValueError:
        return
    raise AssertionError("rules_for(2026) must raise ValueError")


def test_every_year_2027_to_2126_has_at_least_one_line():
    for year in range(2027, 2127):
        assert rules_for(year), f"no rule lines for {year}"
