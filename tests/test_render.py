"""Tests for tools/render.py (loads the real data/2027.json)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

from render import esc, format_date, link_label, render_work, render_year

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "2027.json"

with open(DATA_PATH, encoding="utf-8") as fh:
    DATA = json.load(fh)


def test_esc():
    assert esc('<a & "b">') == "&lt;a &amp; &quot;b&quot;&gt;"


def test_format_date():
    assert format_date("2032-01-01") == "January 1, 2032"


def test_link_label():
    assert (
        link_label("https://cspd.law.duke.edu/publicdomainday/2027")
        == "cspd.law.duke.edu/publicdomainday/2027"
    )


def test_render_year_contains_first_work_and_creators():
    html = render_year(DATA, "2026-12-17")
    assert 'id="frankenstein-1931"' in html
    assert ("Songwriter: Cab Calloway, Clarence Gaskill, Irving Mills · 1931") in html


def test_render_year_contains_joins_on():
    html = render_year(DATA, "2026-12-17")
    assert ('joins on <time datetime="2032-01-01">January 1, 2032</time>') in html


def test_render_year_hides_todos():
    assert "TODO" not in render_year(DATA, "2026-12-17")


def test_render_year_category_order():
    html = render_year(DATA, "2026-12-17")
    names = (">Films<", ">Songs<", ">Books<", ">Art<")
    indexes = [html.index(name) for name in names]
    assert indexes == sorted(indexes)


def test_render_year_since_after_pd_date():
    html = render_year(DATA, "2032-01-01")
    assert (
        "Cab Calloway&#x27;s 1931 recording (since "
        '<time datetime="2032-01-01">January 1, 2032</time>'
    ) in html
    assert "joins on" not in html


def test_script_title_escaped():
    work = {
        "id": "script-work",
        "title": "<script>",
        "category": "art",
        "creators": [{"name": "A Writer"}],
        "published": 1931,
        "pd_date": "2027-01-01",
        "hook": "A hook.",
        "free": ["The work"],
        "protected": [],
        "caveats": [],
        "notes": [],
        "sources": ["https://example.org/source"],
    }
    html = render_work(work, "2026-12-17")
    assert "&lt;script&gt;" in html
    assert "<script>" not in html


def test_http_source_is_plain_text_and_todo_protected_hides_block():
    base = {
        "id": "x",
        "title": "T",
        "category": "art",
        "creators": [{"name": "A Writer"}],
        "published": 1931,
        "pd_date": "2027-01-01",
        "hook": "A hook.",
        "free": ["The work"],
        "protected": [],
        "caveats": [],
        "notes": [],
        "sources": ["http://example.org"],
    }
    html = render_work(base, "2026-12-17")
    assert '<a href="http' not in html

    todo_protected = dict(base, protected=[{"what": "TODO"}])
    assert "Still protected" not in render_work(todo_protected, "2026-12-17")
