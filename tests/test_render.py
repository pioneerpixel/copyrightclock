"""Tests for tools/render.py.

Tests on the real data/2027.json check only properties that hold for any
valid data; specific output is tested on small made-up works.
"""

from __future__ import annotations

import json
import struct
import sys
import zlib
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import render
from render import (
    CATEGORY_LABELS,
    CATEGORY_ORDER,
    cce_date,
    esc,
    format_date,
    link_label,
    render_work,
    render_year,
)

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


def make_work(**overrides):
    """A minimal valid work; tests override only the fields they exercise."""
    work = {
        "id": "w",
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
        "sources": ["https://example.org/source"],
    }
    work.update(overrides)
    return work


def test_render_year_contains_every_work_and_creator():
    html = render_year(DATA, "2026-12-17")
    for work in DATA["works"]:
        assert f'id="{esc(work["id"])}"' in html
        for creator in work["creators"]:
            assert esc(creator["name"]) in html


def test_render_year_hides_todos():
    assert "TODO" not in render_year(DATA, "2026-12-17")


def test_render_year_category_order():
    html = render_year(DATA, "2026-12-17")
    present = {w["category"] for w in DATA["works"]}
    positions = []
    for cat in CATEGORY_ORDER:
        heading = f">{CATEGORY_LABELS[cat]}<"
        if cat in present:
            assert heading in html
            positions.append(html.index(heading))
        else:
            assert heading not in html
    assert positions == sorted(positions)


def test_dated_protected_item_joins_then_moves_to_free():
    work = make_work(
        protected=[{"what": "The sequel", "pd_date": "2032-01-01", "basis": "17 U.S.C. 304"}]
    )
    before = render_work(work, "2026-12-17")
    assert "joins on" in before
    assert "(since" not in before
    after = render_work(work, "2032-01-01")
    assert "joins on" not in after
    assert "The sequel (since" in after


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


def _tiny_png(width, height):
    """A valid PNG of the given size (one grey channel, all zero)."""

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    raw = b"".join(b"\x00" + b"\x00" * width for _ in range(height))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


def test_render_work_proof_block(tmp_path, monkeypatch):
    monkeypatch.setattr(render, "SRC_ROOT", tmp_path)
    img_dir = tmp_path / "assets" / "proofs" / "w"
    img_dir.mkdir(parents=True)
    (img_dir / "reg.png").write_bytes(_tiny_png(12, 7))
    (img_dir / "ren.png").write_bytes(_tiny_png(9, 4))
    work = make_work(
        proof={
            "verdict": "PASS",
            "report": "/assets/proofs/w/w.md",
            "registration": {
                "number": "LP1",
                "date": "1Feb31",
                "claimant": "Reg Claimant",
                "volume": "Reg Volume",
                "text": "REG TEXT; 1Feb31; LP1.",
                "images": [{"src": "/assets/proofs/w/reg.png", "page": 5, "pdf_page": 19}],
            },
            "renewal": {
                "number": "R2",
                "date": "3Mar58",
                "claimant": "Ren Claimant",
                "basis": "PWH",
                "volume": "Ren Volume",
                "text": "REN TEXT; 3Mar58; R2.",
                "images": [{"src": "/assets/proofs/w/ren.png", "page": 6, "pdf_page": 34}],
            },
        }
    )
    html = render_work(work, "2026-12-17")
    assert "<summary>Copyright proof: renewal R2</summary>" in html
    assert "<dt>Registration number</dt><dd>LP1</dd>" in html
    assert "<dt>Publication date</dt><dd>1Feb31</dd>" in html
    assert "<dt>Registration claimant</dt><dd>Reg Claimant</dd>" in html
    assert "<dt>Catalog of Copyright Entries</dt><dd>Reg Volume, p. 5</dd>" in html
    assert "<dt>Renewal number</dt><dd>R2</dd>" in html
    assert "<dt>Renewal date</dt><dd>3Mar58</dd>" in html
    assert "<dt>Renewal claimant</dt><dd>Ren Claimant</dd>" in html
    assert "<dt>Renewal basis</dt><dd>PWH</dd>" in html
    assert "<dt>Catalog of Copyright Entries</dt><dd>Ren Volume, p. 6</dd>" in html
    assert (
        '<img src="/assets/proofs/w/reg.png" loading="lazy" decoding="async" '
        'width="12" height="7" alt="REG TEXT; 1Feb31; LP1.">'
    ) in html
    assert (
        '<img src="/assets/proofs/w/ren.png" loading="lazy" decoding="async" '
        'width="9" height="4" alt="REN TEXT; 3Mar58; R2.">'
    ) in html
    assert "<figcaption>Registration, page 5 (PDF page 19)</figcaption>" in html
    assert "<figcaption>Renewal, page 6 (PDF page 34)</figcaption>" in html
    assert '<a href="/assets/proofs/w/w.md">Full proof report</a>' in html
    assert html.index('<details class="proof"') < html.index('<p class="sources">')


def test_entry_on_two_pages_cites_both_and_captions_each():
    work = make_work(
        proof={
            "verdict": "PASS",
            "report": "/assets/proofs/w/w.md",
            "registration": {
                "volume": "Reg Volume",
                "images": [
                    {"src": "/assets/proofs/w/a.png", "page": 206, "pdf_page": 220},
                    {"src": "/assets/proofs/w/b.png", "page": 207, "pdf_page": 221},
                ],
            },
        }
    )
    html = render_work(work, "2026-12-17")
    assert "<dd>Reg Volume, pp. 206, 207</dd>" in html
    first, second = html.split("<figure>")[1:]
    assert "a.png" in first
    assert "<figcaption>Registration, page 206 (PDF page 220)</figcaption>" in first
    assert "b.png" in second
    assert "<figcaption>Registration, page 207 (PDF page 221)</figcaption>" in second


def test_every_real_proof_renders():
    for work in DATA["works"]:
        if "proof" in work:
            assert '<details class="proof">' in render_work(work, "2026-12-17"), work["id"]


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
                "text": "<script>entry text</script>",
                "images": [
                    {
                        "src": "/assets/proofs/esc-proof/esc-proof-registration.png",
                        "page": 3,
                        "pdf_page": 17,
                    }
                ],
            },
            "renewal": {
                "number": "R&lt;99&gt;",
                "date": "1Jul58",
                "claimant": "Claimant",
                "basis": "PWH",
                "volume": "Vol 2",
                "text": "renewal text",
                "images": [
                    {
                        "src": "/assets/proofs/esc-proof/esc-proof-renewal.png",
                        "page": 4,
                        "pdf_page": 32,
                    }
                ],
            },
        },
    }
    html = render_work(work, "2026-12-17")
    assert "&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;" in html
    assert "<script>" not in html
    assert "Claimant &amp; Co." in html
    assert "&lt;script&gt;entry text&lt;/script&gt;" in html
    assert "<script>entry text</script>" not in html
    assert "<summary>Copyright proof: renewal R&amp;lt;99&amp;gt;</summary>" in html


def test_free_heading_names_date_until_pd_date():
    work = {
        "id": "x",
        "title": "T",
        "category": "art",
        "creators": [{"name": "A Writer"}],
        "published": 1931,
        "pd_date": "2027-01-01",
        "free": ["The work"],
        "protected": [],
        "caveats": [],
        "sources": [],
    }
    before = render_work(work, "2026-12-31")
    assert '<h4>Free to use from <time datetime="2027-01-01">January 1, 2027</time></h4>' in before
    after = render_work(work, "2027-01-01")
    assert "<h4>Free to use</h4>" in after


@pytest.mark.parametrize(
    ("printed", "iso"),
    [
        ("16Nov31", "1931-11-16"),
        ("1Jul58", "1958-07-01"),
        ("31Feb31", None),
        ("16Nox31", None),
        ("TODO", None),
        ("", None),
        (None, None),
    ],
)
def test_cce_date(printed, iso):
    assert cce_date(printed) == iso


def _dated_proof(verdict="PASS", published="16Nov31", renewed="12Oct59"):
    return {
        "verdict": verdict,
        "report": "/assets/proofs/w/w.md",
        "registration": {"date": published},
        "renewal": {"date": renewed, "number": "R1"},
    }


PUBLISHED = "<li><b>Published</b> "
RENEWED = "<li><b>Copyright renewed</b> "


def test_timeline_shows_published_renewed_then_free():
    html = render_work(make_work(proof=_dated_proof()), "2026-12-17")
    published = f'{PUBLISHED}<time datetime="1931-11-16">November 16, 1931</time></li>'
    renewed = f'{RENEWED}<time datetime="1959-10-12">October 12, 1959</time></li>'
    assert '<ol class="term steps-3">' in html
    assert html.index(published) < html.index(renewed) < html.index("Free to use from")


def test_timeline_marks_a_work_free_from_its_date():
    work = make_work()
    assert 'class="term-end waiting"' in render_work(work, "2026-12-31")
    assert 'class="term-end free-now"' in render_work(work, "2027-01-01")


def test_timeline_without_a_proof_gives_the_year_only():
    html = render_work(make_work(), "2026-12-17")
    assert '<ol class="term steps-2">' in html
    assert f"{PUBLISHED}1931</li>" in html
    assert "renewed" not in html


@pytest.mark.parametrize("verdict", ["PENDING", "NOT RENEWED"])
def test_timeline_claims_a_renewal_only_when_the_proof_passed(verdict):
    html = render_work(make_work(proof=_dated_proof(verdict=verdict)), "2026-12-17")
    assert RENEWED not in html


def test_timeline_ignores_a_catalog_date_from_another_year():
    html = render_work(make_work(proof=_dated_proof(published="3Jan32")), "2026-12-17")
    assert f"{PUBLISHED}1931</li>" in html
