"""The home page across a Public Domain Day rollover, in two time zones.

Each case pauses a fake browser clock before the page loads, so the instant is
exact. Every case runs in UTC and in America/Los_Angeles and expects the same
state from both.
"""

from __future__ import annotations

import json
import re
import shutil
from datetime import UTC, datetime, timedelta
from urllib.parse import unquote, urldefrag, urljoin

import pytest
from conftest import REPO, serve_site
from playwright.sync_api import expect

ZONES = ("UTC", "America/Los_Angeles")
# Built before the rollover: the page must be right even if no rebuild has run.
BUILT = "2026-12-31T00:05:00Z"

DATA_2027 = json.loads((REPO / "data" / "2027.json").read_text(encoding="utf-8"))
MADE_UP_2028 = {
    "schema": 1,
    "year": 2028,
    "jurisdiction": "US",
    "works": [
        {
            "id": "made-up-book",
            "title": "Made-up Book",
            "category": "book",
            "creators": [{"name": "Nobody"}],
            "published": 1932,
            "pd_date": "2028-01-01",
            "hook": "A work that exists only in this test.",
            "free": ["The text."],
            "protected": [],
            "caveats": [],
            "sources": ["https://example.com/"],
        }
    ],
}


def _data(tmp_path_factory, *, with_2028):
    """A data folder with a known set of years, so later year files change nothing."""
    root = tmp_path_factory.mktemp("repo")
    data = root / "data"
    data.mkdir()
    # The validator looks for proof files in the src/ folder beside data/.
    shutil.copytree(REPO / "src" / "assets", root / "src" / "assets")
    for name in ("2027.json", "upcoming.json"):
        shutil.copyfile(REPO / "data" / name, data / name)
    if with_2028:
        (data / "2028.json").write_text(json.dumps(MADE_UP_2028), encoding="utf-8")
    return data


@pytest.fixture(scope="module")
def only_2027(tmp_path_factory):
    with serve_site(tmp_path_factory, _data(tmp_path_factory, with_2028=False), BUILT) as url:
        yield url


@pytest.fixture(scope="module")
def with_2028(tmp_path_factory):
    with serve_site(tmp_path_factory, _data(tmp_path_factory, with_2028=True), BUILT) as url:
        yield url


def _counting(year, left, list_year=None, previous=()):
    """Expected state while counting down to `year`."""
    if list_year is None:
        intro = f"On January 1, {year}, these US works published in {year - 96}"
        intro += " enter the public domain."
    else:
        intro = f"The {year} list is in progress. "
        intro += f"The works below joined the US public domain on January 1, {list_year}."
    return {
        "heading": f"Public Domain Day {year}",
        "countdown": left,
        "target": year,
        "intro": intro,
        "list": list_year or year,
        "previous": [f"{y}/" for y in previous],
    }


def _celebrating(year, previous=()):
    """Expected state on January 1 of a year that has a list."""
    return {
        "heading": f"Happy Public Domain Day {year}!",
        "countdown": "",
        "target": None,
        "intro": "These works joined the US public domain today.",
        "list": year,
        "previous": [f"{y}/" for y in previous],
    }


def _ids(data):
    return sorted(work["id"] for work in data["works"])


def _article_ids(page, selector):
    return sorted(page.locator(selector).evaluate_all("els => els.map((el) => el.id)"))


def _open(browser, base_url, zone, at):
    """A home page whose clock is stopped at `at` before any script runs."""
    context = browser.new_context(base_url=base_url, timezone_id=zone, locale="en-US")
    page = context.new_page()
    errors = []
    page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.clock.install(time=at - timedelta(minutes=1))
    page.clock.pause_at(at)
    page.goto("/")
    return context, page, errors


def _check_text(page):
    text = page.title() + page.locator("body").inner_text()
    assert not re.search(r"NaN|undefined|Invalid Date", text)


def _check_notes(page, zone, target):
    """The time zone note and the screen reader sentence; `target` is None on January 1."""
    note = page.locator("#tz-note")
    spoken = page.locator("#countdown-sr")
    if target is None:
        expect(note).to_have_text("Celebrating January 1 in UTC.")
        expect(spoken).to_have_text("")
        return
    # Midnight UTC as the visitor's own calendar and clock show it.
    day = f"January 1, {target}" if zone == "UTC" else f"December 31, {target - 1}"
    hour = "12:00" if zone == "UTC" else "4:00"
    name = page.evaluate("Intl.DateTimeFormat().resolvedOptions().timeZone")
    expect(note).to_have_text(
        re.compile(
            rf"^Counting down to midnight UTC\. That's {day}\D+{hour}\D+"
            rf"where you are \({re.escape(name)}\)\.$"
        )
    )
    expect(spoken).to_have_text(re.compile(rf"^\d.* until Public Domain Day {target}\.$"))


def _check(page, errors, zone, expected, lists):
    """The home page shows `expected` and nothing broken."""
    works = lists[expected["list"]]
    expect(page.locator("#heading")).to_have_text(expected["heading"])
    expect(page.locator("#countdown")).to_have_text(expected["countdown"])
    expect(page.locator("#intro")).to_have_text(expected["intro"])
    expect(page.locator("#list article")).to_have_count(len(works["works"]))
    assert _article_ids(page, "#list article") == _ids(works)
    expect(page).to_have_title(expected["heading"])
    _check_notes(page, zone, expected["target"])
    if expected["previous"]:
        expect(page.locator("#previous")).to_be_visible()
    else:
        expect(page.locator("#previous")).to_be_hidden()
    previous = page.locator("#previous-list a")
    assert (
        previous.evaluate_all("els => els.map((el) => el.getAttribute('href'))")
        == (expected["previous"])
    )

    _check_text(page)
    spoken = page.locator("#countdown-sr").text_content()
    assert not re.search(r"NaN|undefined", spoken)
    for text in (page.locator(".hero").inner_text(), spoken):
        assert not re.search(r"-\d", text), f"negative number in {text!r}"
    assert errors == []


def _check_pages_and_links(page, errors, base_url, lists):
    """Each year page lists its data's works; every internal link resolves."""
    bodies = {}

    def body_of(url):
        if url not in bodies:
            response = page.request.get(url)
            assert response.ok, f"{url} returned {response.status}"
            bodies[url] = response.body().decode("utf-8", errors="replace")
        return bodies[url]

    def check_links():
        hrefs = page.locator("a[href]").evaluate_all("els => els.map((el) => el.href)")
        assert hrefs
        for href in hrefs:
            url, fragment = urldefrag(urljoin(page.url, href))
            if not url.startswith(base_url):
                continue
            body = body_of(url)
            # "#top" scrolls to the top in every browser, with no such id needed.
            if fragment and fragment != "top":
                assert f'id="{unquote(fragment)}"' in body, f"no #{fragment} at {url}"

    check_links()  # the home page, as it is now
    for year, data in lists.items():
        response = page.goto(f"/{year}/")
        assert response.ok
        assert _article_ids(page, "article.work") == _ids(data)
        for work in data["works"]:
            expect(page.locator(f"article#{work['id']}")).to_contain_text(work["title"])
        _check_text(page)
        check_links()
    response = page.goto("/calendar/")
    assert response.ok
    _check_text(page)
    check_links()
    assert errors == []


LISTS_2027 = {2027: DATA_2027}
LISTS_2028 = {2027: DATA_2027, 2028: MADE_UP_2028}


@pytest.mark.parametrize(
    ("iso", "expected"),
    [
        ("2026-12-31T23:59:59", _counting(2027, "0 days 00:00:01")),
        ("2027-01-01T00:00:00", _celebrating(2027)),
        ("2027-01-01T00:00:01", _celebrating(2027)),
        ("2027-01-01T23:59:59", _celebrating(2027)),
        ("2027-01-02T00:00:00", _counting(2028, "364 days 00:00:00", 2027, [2027])),
        ("2027-01-04T12:00:00", _counting(2028, "361 days 12:00:00", 2027, [2027])),
    ],
)
@pytest.mark.parametrize("zone", ZONES)
def test_instant(browser, only_2027, zone, iso, expected):
    at = datetime.fromisoformat(iso).replace(tzinfo=UTC)
    context, page, errors = _open(browser, only_2027, zone, at)
    try:
        _check(page, errors, zone, expected, LISTS_2027)
        _check_pages_and_links(page, errors, only_2027, LISTS_2027)
    finally:
        context.close()


@pytest.mark.parametrize(
    ("site", "iso", "before", "after"),
    [
        pytest.param(
            "only_2027",
            "2026-12-31T23:59:58",
            _counting(2027, "0 days 00:00:02"),
            _celebrating(2027),
            id="2027_starts",
        ),
        pytest.param(
            "only_2027",
            "2027-01-01T23:59:58",
            _celebrating(2027),
            _counting(2028, "363 days 23:59:57", 2027, [2027]),
            id="2027_ends",
        ),
        pytest.param(
            "only_2027",
            "2027-12-31T23:59:58",
            _counting(2028, "0 days 00:00:02", 2027, [2027]),
            # No 2028 list, so no celebration: straight on to 2029.
            _counting(2029, "365 days 23:59:57", 2027, [2027]),
            id="2028_without_a_list",
        ),
        pytest.param(
            "with_2028",
            "2027-12-31T23:59:58",
            _counting(2028, "0 days 00:00:02", previous=[2027]),
            _celebrating(2028, [2027]),
            id="2028_starts",
        ),
        pytest.param(
            "with_2028",
            "2028-01-01T23:59:58",
            _celebrating(2028, [2027]),
            _counting(2029, "364 days 23:59:57", 2028, [2028, 2027]),
            id="2028_ends",
        ),
    ],
)
@pytest.mark.parametrize("zone", ZONES)
def test_page_left_open(browser, request, zone, site, iso, before, after):
    base_url = request.getfixturevalue(site)
    lists = LISTS_2028 if site == "with_2028" else LISTS_2027
    at = datetime.fromisoformat(iso).replace(tzinfo=UTC)
    context, page, errors = _open(browser, base_url, zone, at)
    try:
        _check(page, errors, zone, before, lists)
        page.evaluate("window.sameDocument = true")
        page.clock.run_for(5000)
        _check(page, errors, zone, after, lists)
        assert page.evaluate("window.sameDocument") is True, "the page reloaded"
        _check_pages_and_links(page, errors, base_url, lists)
    finally:
        context.close()
