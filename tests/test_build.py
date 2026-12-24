"""Build tests: the build writes a complete static site into OUT."""

from __future__ import annotations

import json
import re
import shutil
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

from build import BASE_URL, OG_IMAGE

BUILD = Path(__file__).resolve().parent.parent / "tools" / "build.py"
REPO = Path(__file__).resolve().parent.parent
DATA = Path(__file__).resolve().parent.parent / "data"
NOW = "2026-12-17T00:00:00Z"
YEARS = sorted(int(p.stem) for p in DATA.glob("[0-9][0-9][0-9][0-9].json"))


def work_count(year):
    return len(json.loads((DATA / f"{year}.json").read_text(encoding="utf-8"))["works"])


EXPECTED_FILES = [
    "index.html",
    "2027/index.html",
    "fragments/2027.html",
    "data/2027.json",
    "data/upcoming.json",
    "css/style.css",
    "_headers",
    "404.html",
    ".dist-marker",
    "sitemap.xml",
    "robots.txt",
    "assets/og.png",
]


def run_build(tmp_path, now=NOW, data_dir=None, extra=None):
    args = [
        sys.executable,
        str(BUILD),
        "--out",
        str(tmp_path / "out"),
        "--data",
        str(data_dir if data_dir is not None else DATA),
        "--now",
        now,
    ]
    if extra:
        args.extend(extra)
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8")


def test_build_writes_all_expected_files(tmp_path):
    result = run_build(tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.startswith(f"BUILT {tmp_path / 'out'} years={len(YEARS)}")
    for name in EXPECTED_FILES:
        assert (tmp_path / "out" / name).is_file(), name


def test_2027_page_works(tmp_path):
    run_build(tmp_path)
    page = (tmp_path / "out" / "2027" / "index.html").read_text(encoding="utf-8")
    assert "enter the public domain" in page
    assert page.count('<article class="work"') == work_count(2027)


def test_entered_tense_after_pd_day(tmp_path):
    run_build(tmp_path, now="2027-03-01T00:00:00Z")
    page = (tmp_path / "out" / "2027" / "index.html").read_text(encoding="utf-8")
    assert "entered the public domain" in page


def test_site_config(tmp_path):
    run_build(tmp_path)
    page = (tmp_path / "out" / "index.html").read_text(encoding="utf-8")
    assert 'id="site-config"' in page
    assert f'"years": {json.dumps(YEARS)}' in page


def test_no_todo_in_any_html(tmp_path):
    run_build(tmp_path)
    for html_file in sorted((tmp_path / "out").rglob("*.html")):
        assert "TODO" not in html_file.read_text(encoding="utf-8"), html_file


def test_broken_data_fails_build(tmp_path):
    broken = tmp_path / "data"
    shutil.copytree(DATA, broken)
    shutil.copytree(REPO / "src" / "assets" / "proofs", broken.parent / "src" / "assets" / "proofs")
    work_file = broken / "2027.json"
    data = json.loads(work_file.read_text(encoding="utf-8"))
    del data["works"][0]["title"]
    work_file.write_text(json.dumps(data), encoding="utf-8")
    result = run_build(tmp_path, data_dir=broken)
    assert result.returncode == 1
    assert result.stdout.startswith("FAIL problems=1\n")
    assert "missing field: title" in result.stdout


def test_refuses_unmarked_output_dir(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / "unrelated.txt").write_text("keep me", encoding="utf-8")
    result = run_build(tmp_path)
    assert result.returncode == 2
    assert "refusing to overwrite" in result.stdout
    assert (out / "unrelated.txt").is_file()


def test_rebuild_into_marked_output_dir(tmp_path):
    assert run_build(tmp_path).returncode == 0
    assert run_build(tmp_path).returncode == 0
    assert (tmp_path / "out" / "index.html").is_file()


def calendar_section(html: str, year: int) -> str:
    """Return the inner text of one calendar <section class="pd-year"> by year id."""
    marker = f'id="y{year}"'
    for part in html.split('<section class="pd-year"'):
        if marker in part:
            return part
    raise AssertionError(f"no calendar section for year {year}")


def test_calendar_has_100_years(tmp_path):
    result = run_build(tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
    calendar = (tmp_path / "out" / "calendar" / "index.html").read_text(encoding="utf-8")
    assert calendar.count('class="pd-year"') == 100
    sections = calendar.split('<section class="pd-year"')[1:]
    assert 'id="y2027"' in sections[0]
    assert 'id="y2126"' in sections[-1]


def test_calendar_2027_section(tmp_path):
    run_build(tmp_path)
    calendar = (tmp_path / "out" / "calendar" / "index.html").read_text(encoding="utf-8")
    section = calendar_section(calendar, 2027)
    assert "US works published in 1931" in section
    assert "Sound recordings published in 1926" in section
    assert f"My list for 2027</a> ({work_count(2027)} works)" in section


def test_calendar_dated_protected_item_shows_in_its_year(tmp_path):
    run_build(tmp_path)
    calendar = (tmp_path / "out" / "calendar" / "index.html").read_text(encoding="utf-8")
    section = calendar_section(calendar, 2032)
    assert "Sound recordings published in 1931" in section
    assert "(since" not in section


def test_calendar_window_starts_next_year_after_new_years_day(tmp_path):
    result = run_build(tmp_path, now="2027-01-01T00:00:00Z")
    assert result.returncode == 0, result.stdout + result.stderr
    calendar = (tmp_path / "out" / "calendar" / "index.html").read_text(encoding="utf-8")
    sections = calendar.split('<section class="pd-year"')[1:]
    assert 'id="y2027"' in sections[0]

    result = run_build(tmp_path, now="2027-01-02T00:00:00Z")
    assert result.returncode == 0, result.stdout + result.stderr
    calendar = (tmp_path / "out" / "calendar" / "index.html").read_text(encoding="utf-8")
    sections = calendar.split('<section class="pd-year"')[1:]
    assert 'id="y2028"' in sections[0]


def test_calendar_shows_queued_item(tmp_path):
    broken = tmp_path / "data"
    shutil.copytree(DATA, broken)
    shutil.copytree(
        REPO / "src" / "assets" / "proofs",
        broken.parent / "src" / "assets" / "proofs",
    )
    upcoming = {
        "schema": 1,
        "items": [
            {
                "id": "q",
                "title": "Queued Film",
                "category": "film",
                "published": 1942,
                "pd_date": "2038-01-01",
                "sources": ["https://example.org/q"],
            }
        ],
    }
    (broken / "upcoming.json").write_text(json.dumps(upcoming), encoding="utf-8")
    result = run_build(tmp_path, data_dir=broken)
    assert result.returncode == 0, result.stdout + result.stderr
    calendar = (tmp_path / "out" / "calendar" / "index.html").read_text(encoding="utf-8")
    section = calendar_section(calendar, 2038)
    assert "Queued Film (1942)" in section


def test_proof_referenced_files_exist_in_dist(tmp_path):
    run_build(tmp_path)
    data = json.loads((DATA / "2027.json").read_text(encoding="utf-8"))
    out = tmp_path / "out"
    for work in data.get("works", []):
        proof = work.get("proof")
        if not isinstance(proof, dict):
            continue
        assert (out / proof["report"].lstrip("/")).is_file(), proof["report"]
        for section in ("registration", "renewal"):
            entries = proof.get(section)
            if not isinstance(entries, dict):
                continue
            for image in entries.get("images", []):
                assert (out / image["src"].lstrip("/")).is_file(), image


@pytest.mark.parametrize(
    ("page", "label"),
    [
        ("index.html", "Countdown"),
        ("2027/index.html", "2027 list"),
        ("calendar/index.html", "100-year calendar"),
        ("404.html", None),
    ],
)
def test_navigation_marks_the_current_page(tmp_path, page, label):
    run_build(tmp_path)
    html = (tmp_path / "out" / page).read_text(encoding="utf-8")
    assert html.index('aria-label="Site"') < html.index("<h1")
    current = re.findall(r'aria-current="page">([^<]*)<', html)
    assert current == ([label] if label else [])


def test_calendar_jump_links_all_have_a_year_to_land_on(tmp_path):
    run_build(tmp_path)
    calendar = (tmp_path / "out" / "calendar" / "index.html").read_text(encoding="utf-8")
    stops = re.findall(r'<li><a href="#y(\d{4})">', calendar)
    assert stops == ["2027", *(str(year) for year in range(2030, 2121, 10))]
    for year in stops:
        assert f'<h2 id="y{year}">' in calendar


def test_calendar_dates_only_what_is_not_january_1(tmp_path):
    run_build(tmp_path)
    calendar = (tmp_path / "out" / "calendar" / "index.html").read_text(encoding="utf-8")
    assert "January 1, 2028" not in calendar_section(calendar, 2028)
    assert "February 15, 2067" in calendar_section(calendar, 2067)


def pages(out):
    """Every built page (fragments are pieces of one, not pages)."""
    return {
        p.relative_to(out).as_posix(): p.read_text(encoding="utf-8")
        for p in out.rglob("*.html")
        if p.parent.name != "fragments"
    }


def test_header_and_meta_csp_agree(tmp_path):
    run_build(tmp_path)
    out = tmp_path / "out"
    headers = (out / "_headers").read_text(encoding="utf-8")
    header = re.search(r"Content-Security-Policy: (.+)", headers).group(1)
    directives = [d.strip() for d in header.split(";")]
    # A meta tag can't carry frame-ancestors; everything else must match.
    expected = [d for d in directives if not d.startswith("frame-ancestors")]
    for name, html in pages(out).items():
        meta = re.search(r'http-equiv="Content-Security-Policy" content="([^"]+)"', html)
        assert [d.strip() for d in meta.group(1).split(";")] == expected, name
    assert "unsafe" not in header
    assert "*" not in header


def test_every_page_has_matching_canonical_and_sharing_tags(tmp_path):
    run_build(tmp_path)
    built = pages(tmp_path / "out")
    assert set(built) >= {"index.html", "2027/index.html", "calendar/index.html", "404.html"}
    for name, html in built.items():
        path = "404" if name == "404.html" else name.removesuffix("index.html")
        assert re.findall(r'<link rel="canonical" href="([^"]+)">', html) == [BASE_URL + path]
        tags = dict(re.findall(r'<meta (?:property|name)="([^"]+)" content="([^"]*)">', html))
        assert tags["og:url"] == BASE_URL + path, name
        assert tags["og:title"] == re.search(r"<title>(.*)</title>", html).group(1), name
        assert tags["og:description"] == tags["description"], name
        assert tags["og:type"] == "website", name
        assert tags["og:image"] == BASE_URL + OG_IMAGE, name
        assert tags["twitter:card"] == "summary_large_image", name


def test_sharing_image_is_1200_by_630(tmp_path):
    run_build(tmp_path)
    png = (tmp_path / "out" / OG_IMAGE).read_bytes()
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", png[16:24]) == (1200, 630)


def test_sitemap_lists_only_pages_that_exist(tmp_path):
    run_build(tmp_path)
    out = tmp_path / "out"
    tree = ET.parse(out / "sitemap.xml")
    urls = [loc.text for loc in tree.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
    assert BASE_URL in urls
    assert BASE_URL + "calendar/" in urls
    for year in YEARS:
        assert f"{BASE_URL}{year}/" in urls
    for url in urls:
        assert url.startswith(BASE_URL), url
        assert "fragments" not in url, url
        assert (out / url.removeprefix(BASE_URL) / "index.html").is_file(), url
    robots = (out / "robots.txt").read_text(encoding="utf-8")
    assert f"Sitemap: {BASE_URL}sitemap.xml" in robots


def test_removed_privacy_claims_stay_removed(tmp_path):
    run_build(tmp_path)
    files = [REPO / "README.md", REPO / "DESIGN.md", *(tmp_path / "out").rglob("*.html")]
    for path in files:
        text = " ".join(path.read_text(encoding="utf-8").split())
        assert not re.search(r"\bno (tracking|analytics|third[- ]party)", text, re.I), path
