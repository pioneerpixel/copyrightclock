"""Validator tests: each check fails on a mini dataset broken one way at a time."""

import json
import subprocess
import sys
from pathlib import Path

VALIDATE = Path(__file__).resolve().parent.parent / "tools" / "validate.py"

WORK = {
    "id": "test-work",
    "title": "Test Work",
    "category": "book",
    "creators": [{"name": "Test Author", "role": "author"}],
    "published": 1931,
    "pd_date": "2027-01-01",
    "hook": "A hook.",
    "free": ["The book"],
    "protected": [],
    "caveats": [],
    "sources": ["https://example.org/source"],
}

UPCOMING = {"schema": 1, "items": []}


def write_dataset(tmp_path, works=None, upcoming=None):
    if works is None:
        works = [WORK]
    if upcoming is None:
        upcoming = UPCOMING
    year_file = {
        "schema": 1,
        "year": 2027,
        "jurisdiction": "US",
        "works": works,
    }
    (tmp_path / "2027.json").write_text(json.dumps(year_file), encoding="utf-8")
    (tmp_path / "upcoming.json").write_text(json.dumps(upcoming), encoding="utf-8")


def run_validator(tmp_path=None, *extra):
    args = [sys.executable, str(VALIDATE)]
    if tmp_path is not None:
        args.extend(["--data", str(tmp_path)])
    args.extend(extra)
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8")


def assert_broken(result, fragment):
    assert result.returncode == 1
    assert "FAIL problems=" in result.stdout
    assert fragment in result.stdout


def test_valid_minimal_passes(tmp_path):
    write_dataset(tmp_path)
    result = run_validator(tmp_path)
    assert result.returncode == 0
    assert result.stdout.startswith("OK years=1 works=1 upcoming=0 todos=0")


def test_missing_title(tmp_path):
    work = dict(WORK)
    del work["title"]
    write_dataset(tmp_path, works=[work])
    assert_broken(run_validator(tmp_path), "missing field: title")


def test_unknown_field(tmp_path):
    work = dict(WORK)
    work["soruces"] = []
    write_dataset(tmp_path, works=[work])
    assert_broken(run_validator(tmp_path), "unknown field: soruces")


def test_bad_category(tmp_path):
    work = dict(WORK)
    work["category"] = "movie"
    write_dataset(tmp_path, works=[work])
    assert_broken(run_validator(tmp_path), "bad category: movie")


def test_bad_date_format(tmp_path):
    work = dict(WORK)
    work["pd_date"] = "2027-1-1"
    write_dataset(tmp_path, works=[work])
    assert_broken(run_validator(tmp_path), "bad date: 2027-1-1")


def test_wrong_pd_date(tmp_path):
    work = dict(WORK)
    work["pd_date"] = "2026-01-01"
    write_dataset(tmp_path, works=[work])
    assert_broken(run_validator(tmp_path), "pd_date must be 2027-01-01")


def test_published_year_mismatch(tmp_path):
    work = dict(WORK)
    work["published"] = 1930
    write_dataset(tmp_path, works=[work])
    assert_broken(run_validator(tmp_path), "published 1930 does not enter in 2027")


def test_pd_basis_allows_mismatch(tmp_path):
    work = dict(WORK)
    work["published"] = 1930
    work["pd_basis"] = "Test reason"
    write_dataset(tmp_path, works=[work])
    result = run_validator(tmp_path)
    assert result.returncode == 0


def test_no_sources(tmp_path):
    work = dict(WORK)
    work["sources"] = []
    write_dataset(tmp_path, works=[work])
    assert_broken(run_validator(tmp_path), "needs at least one source")


def test_non_https_source(tmp_path):
    work = dict(WORK)
    work["sources"] = ["http://example.org/x"]
    write_dataset(tmp_path, works=[work])
    assert_broken(run_validator(tmp_path), "source must be an https URL")


def test_protected_date_not_after(tmp_path):
    work = dict(WORK)
    work["protected"] = [{"what": "X", "pd_date": "2027-01-01"}]
    write_dataset(tmp_path, works=[work])
    assert_broken(run_validator(tmp_path), "must be after 2027-01-01")


def test_duplicate_id(tmp_path):
    write_dataset(tmp_path, works=[dict(WORK), dict(WORK)])
    assert_broken(run_validator(tmp_path), "duplicate id: test-work")


def test_year_mismatch_with_file_name(tmp_path):
    write_dataset(tmp_path)
    data = json.loads((tmp_path / "2027.json").read_text(encoding="utf-8"))
    (tmp_path / "2028.json").write_text(json.dumps(data), encoding="utf-8")
    assert_broken(run_validator(tmp_path), "year must be 2028")


def test_invalid_json(tmp_path):
    (tmp_path / "2027.json").write_text('{"schema": 1, }', encoding="utf-8")
    (tmp_path / "upcoming.json").write_text(json.dumps(UPCOMING), encoding="utf-8")
    assert_broken(run_validator(tmp_path), "invalid JSON at line")


def test_duplicate_key(tmp_path):
    text = (
        '{"schema": 1, "year": 2027, "jurisdiction": "US", "works": ['
        '{"id": "test-work", "title": "First", "title": "Second", '
        '"category": "book", "creators": [{"name": "Test Author", "role": "author"}], '
        '"published": 1931, "pd_date": "2027-01-01", "hook": "A hook.", '
        '"free": ["The book"], "protected": [], "caveats": [], '
        '"sources": ["https://example.org/source"]}'
        "]}"
    )
    (tmp_path / "2027.json").write_text(text, encoding="utf-8")
    (tmp_path / "upcoming.json").write_text(json.dumps(UPCOMING), encoding="utf-8")
    assert_broken(run_validator(tmp_path), "duplicate key: title")


def test_todo_non_strict_passes(tmp_path):
    work = dict(WORK)
    work["hook"] = "TODO"
    write_dataset(tmp_path, works=[work])
    result = run_validator(tmp_path)
    assert result.returncode == 0
    assert "todos=1" in result.stdout


def test_todo_strict_fails(tmp_path):
    work = dict(WORK)
    work["hook"] = "TODO"
    write_dataset(tmp_path, works=[work])
    assert_broken(run_validator(tmp_path, "--strict"), "TODO not filled in")


def test_upcoming_missing(tmp_path):
    write_dataset(tmp_path)
    (tmp_path / "upcoming.json").unlink()
    assert_broken(run_validator(tmp_path), "upcoming.json: missing")


def test_upcoming_item_for_curated_year(tmp_path):
    item = {
        "id": "q",
        "title": "Q",
        "category": "film",
        "pd_date": "2027-01-01",
        "sources": ["https://example.org/q"],
    }
    write_dataset(tmp_path, upcoming={"schema": 1, "items": [item]})
    assert_broken(
        run_validator(tmp_path),
        "2027 already has a list; move this item into 2027.json",
    )


def test_upcoming_published_mismatch(tmp_path):
    item = {
        "id": "q",
        "title": "Q",
        "category": "film",
        "published": 1942,
        "pd_date": "2037-01-01",
        "sources": ["https://example.org/q"],
    }
    write_dataset(tmp_path, upcoming={"schema": 1, "items": [item]})
    assert_broken(run_validator(tmp_path), "does not follow published 1942")


def test_upcoming_valid_item_counts(tmp_path):
    item = {
        "id": "q",
        "title": "Q",
        "category": "film",
        "published": 1942,
        "pd_date": "2038-01-01",
        "sources": ["https://example.org/q"],
    }
    write_dataset(tmp_path, upcoming={"schema": 1, "items": [item]})
    result = run_validator(tmp_path)
    assert result.returncode == 0
    assert "upcoming=1" in result.stdout


def test_repo_data_passes():
    result = run_validator()
    assert result.returncode == 0
    assert result.stdout.startswith("OK years=")
