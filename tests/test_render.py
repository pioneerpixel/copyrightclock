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
    assert ("Director: James Whale") in html
    assert ("Actor: Boris Karloff") in html


def test_render_year_contains_joins_on():
    html = render_year(DATA, "2026-12-17")
    assert "joins on" not in html


def test_render_year_hides_todos():
    assert "TODO" not in render_year(DATA, "2026-12-17")


def test_render_year_category_order():
    html = render_year(DATA, "2026-12-17")
    assert ">Films<" in html
    assert ">Songs<" not in html
    assert ">Books<" not in html
    assert ">Art<" not in html


def test_render_year_since_after_pd_date():
    html = render_year(DATA, "2032-01-01")
    assert "joins on" not in html
    assert "(since" not in html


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


def test_render_work_proof_block():
    work = DATA["works"][0]
    html = render_work(work, "2026-12-17")
    assert '<details class="proof">' in html
    assert "<summary>Copyright proof: renewed R243591 (12Oct59)</summary>" in html
    assert "<dt>Registration number</dt><dd>LP2631</dd>" in html
    assert "<dt>Registration date</dt><dd>16Nov31</dd>" in html
    assert "<dt>Registration claimant</dt><dd>Universal Pictures Corp.</dd>" in html
    assert (
        "<dt>Catalog of Copyright Entries</dt>"
        "<dd>Cumulative Series, Motion Pictures 1912-1939, p. 295</dd>"
    ) in html
    assert "<dt>Renewal number</dt><dd>R243591</dd>" in html
    assert "<dt>Renewal date</dt><dd>12Oct59</dd>" in html
    assert "<dt>Renewal claimant</dt><dd>Universal Pictures Co., Inc.</dd>" in html
    assert "<dt>Renewal basis</dt><dd>PWH</dd>" in html
    assert (
        "<dt>Catalog of Copyright Entries</dt>"
        "<dd>Third Series, Vol. 13, Parts 12-13: Motion Pictures and Filmstrips, 1959, "
        "p. 119</dd>"
    ) in html
    assert (
        '<img src="/assets/proofs/frankenstein-1931/'
        'frankenstein-1931-registration.png" '
        'loading="lazy" decoding="async" width="556" height="300" alt="'
    ) in html
    assert (
        '<img src="/assets/proofs/frankenstein-1931/'
        'frankenstein-1931-renewal.png" '
        'loading="lazy" decoding="async" width="453" height="175" alt="'
    ) in html
    assert (
        '<a href="/assets/proofs/frankenstein-1931/frankenstein-1931.md">Full proof report</a>'
    ) in html
    assert html.index('<details class="proof"') < html.index('<p class="sources">')


def test_render_work_without_proof_omits_details():
    work = {
        "id": "no-proof",
        "title": "No Proof",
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
    assert '<details class="proof"' not in html
    assert "Full proof report" not in html


def test_render_work_proof_escapes_values():
    work = {
        "id": "esc-proof",
        "title": "Esc",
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
        "proof": {
            "verdict": "PASS",
            "report": "/assets/proofs/esc-proof/esc-proof.md",
            "registration": {
                "number": '<script>alert("x")</script>',
                "date": "1Feb31",
                "claimant": "Claimant & Co.",
                "volume": "Vol, 1",
                "page": 3,
                "text": "<script>entry text</script>",
                "images": ["/assets/proofs/esc-proof/esc-proof-registration.png"],
            },
            "renewal": {
                "number": "R&lt;99&gt;",
                "date": "1Jul58",
                "claimant": "Claimant",
                "basis": "PWH",
                "volume": "Vol 2",
                "page": 4,
                "text": "renewal text",
                "images": ["/assets/proofs/esc-proof/esc-proof-renewal.png"],
            },
        },
    }
    html = render_work(work, "2026-12-17")
    assert "&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;" in html
    assert "<script>" not in html
    assert "Claimant &amp; Co." in html
    assert "&lt;script&gt;entry text&lt;/script&gt;" in html
    assert "<script>entry text</script>" not in html
    assert "<summary>Copyright proof: renewed R&amp;lt;99&amp;gt; (1Jul58)</summary>" in html
