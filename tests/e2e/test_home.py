"""Browser tests for src/js/home.js.

Every test installs a fixed clock before going to a URL, so the results do
not depend on the real date. Zones other than UTC use a browser context with
a matching timezone_id.
"""

from __future__ import annotations

import json
import re
import shutil
import time
from datetime import UTC, datetime

import pytest
from conftest import REPO, serve_site
from playwright.sync_api import expect

AFTER_PD_DAY = "2027-01-02T00:05:00Z"


def _new_page(browser, base_url, **kwargs):
    context = browser.new_context(base_url=base_url, **kwargs)
    page = context.new_page()
    return context, page


def _data_copy(tmp_path_factory):
    """A data folder holding only 2027, so later real year files change nothing."""
    root = tmp_path_factory.mktemp("repo")
    data = root / "data"
    data.mkdir()
    # The validator looks for proof files in the src/ folder beside data/.
    shutil.copytree(REPO / "src" / "assets", root / "src" / "assets")
    for name in ("2027.json", "upcoming.json"):
        shutil.copyfile(REPO / "data" / name, data / name)
    return data


@pytest.fixture(scope="module")
def site_2027(tmp_path_factory):
    with serve_site(tmp_path_factory, _data_copy(tmp_path_factory), AFTER_PD_DAY) as url:
        yield url


@pytest.fixture(scope="module")
def site_2028(tmp_path_factory):
    data = _data_copy(tmp_path_factory)
    work = {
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
    year = {"schema": 1, "year": 2028, "jurisdiction": "US", "works": [work]}
    (data / "2028.json").write_text(json.dumps(year), encoding="utf-8")
    with serve_site(tmp_path_factory, data, AFTER_PD_DAY) as url:
        yield url


def test_before_pd_day(browser, base_url):
    context, page = _new_page(browser, base_url)
    try:
        page.clock.install(time=datetime(2026, 12, 17, 12, tzinfo=UTC))
        page.goto("/")
        expect(page.locator("h1")).to_have_text("Public Domain Day 2027")
        expect(page.locator("#list article")).to_have_count(7)
        expect(page.locator("#countdown")).to_have_text(re.compile(r"^\d+ days? \d\d:\d\d:\d\d$"))
        expect(page.locator("#tz-note")).to_contain_text("midnight UTC")
    finally:
        context.close()


def test_midnight_flip(browser, base_url):
    context, page = _new_page(browser, base_url)
    try:
        page.clock.install(time=datetime(2026, 12, 31, 23, 59, 50, tzinfo=UTC))
        page.goto("/")
        expect(page.locator("h1")).to_have_text("Public Domain Day 2027")
        page.clock.run_for(15000)
        expect(page.locator("h1")).to_have_text("Happy Public Domain Day 2027!")
    finally:
        context.close()


def test_utc_ignores_visitor_zone(browser, base_url):
    context, page = _new_page(browser, base_url, timezone_id="Pacific/Auckland")
    try:
        page.clock.install(time=datetime(2026, 12, 31, 12, tzinfo=UTC))
        page.goto("/")
        expect(page.locator("h1")).to_have_text("Public Domain Day 2027")
    finally:
        context.close()


def test_local_in_auckland(browser, base_url):
    context, page = _new_page(browser, base_url, timezone_id="Pacific/Auckland")
    try:
        page.clock.install(time=datetime(2026, 12, 31, 12, tzinfo=UTC))
        page.goto("/?tz=local")
        expect(page.locator("h1")).to_have_text("Happy Public Domain Day 2027!")
        expect(page.locator("#tz-note")).to_contain_text("Pacific/Auckland")
        expect(page.locator("#tz-toggle")).to_have_text("Use UTC instead")
    finally:
        context.close()


def test_los_angeles(browser, base_url):
    when = datetime(2027, 1, 1, 3, tzinfo=UTC)
    context = browser.new_context(timezone_id="America/Los_Angeles", base_url=base_url)
    try:
        local_page = context.new_page()
        local_page.clock.install(time=when)
        local_page.goto("/?tz=local")
        expect(local_page.locator("h1")).to_have_text("Public Domain Day 2027")

        utc_page = context.new_page()
        utc_page.clock.install(time=when)
        utc_page.goto("/")
        expect(utc_page.locator("h1")).to_have_text("Happy Public Domain Day 2027!")
    finally:
        context.close()


@pytest.mark.parametrize(
    "when",
    [datetime(2027, 1, 2, 9, tzinfo=UTC), datetime(2027, 7, 1, 12, tzinfo=UTC)],
    ids=["january_2", "mid_2027"],
)
def test_next_list_in_progress(browser, site_2027, when):
    context, page = _new_page(browser, site_2027)
    try:
        page.clock.install(time=when)
        page.goto("/")
        expect(page.locator("h1")).to_have_text("Public Domain Day 2028")
        expect(page.locator("#countdown")).to_have_text(re.compile(r"^\d+ days? \d\d:\d\d:\d\d$"))
        expect(page.locator("#intro")).to_have_text(
            "The 2028 list is in progress. "
            "The works below joined the US public domain on January 1, 2027."
        )
        expect(page.locator("#list article")).to_have_count(7)
        # Built after January 1: nothing may still read as waiting to be free.
        expect(page.locator("#list")).not_to_contain_text("Free to use from")
        expect(page.locator("#previous a[href='2027/']")).to_be_visible()
        assert page.request.get(f"{site_2027}2027/").ok
    finally:
        context.close()


def test_switches_to_2028_list_once_it_exists(browser, site_2028):
    context, page = _new_page(browser, site_2028)
    try:
        page.clock.install(time=datetime(2027, 7, 1, 12, tzinfo=UTC))
        page.goto("/")
        expect(page.locator("h1")).to_have_text("Public Domain Day 2028")
        expect(page.locator("#intro")).not_to_contain_text("in progress")
        expect(page.locator("#list article")).to_have_count(1)
        expect(page.locator("#list h3")).to_have_text("Made-up Book")
    finally:
        context.close()


def test_previous_hidden(browser, base_url):
    context, page = _new_page(browser, base_url)
    try:
        page.clock.install(time=datetime(2026, 12, 17, 12, tzinfo=UTC))
        page.goto("/")
        expect(page.locator("#previous")).to_be_hidden()
    finally:
        context.close()


def test_no_javascript(browser, base_url):
    context = browser.new_context(java_script_enabled=False, base_url=base_url)
    try:
        page = context.new_page()
        page.goto("/")
        expect(page.locator("noscript a[href='2027/']")).to_be_visible()
        page.goto("/2027/")
        expect(page.locator("article.work")).to_have_count(7)
    finally:
        context.close()


def test_title(browser, base_url):
    context, page = _new_page(browser, base_url)
    try:
        page.clock.install(time=datetime(2026, 12, 17, 12, tzinfo=UTC))
        page.goto("/")
        expect(page).to_have_title("Public Domain Day 2027")
    finally:
        context.close()


def test_fragment_404_shows_status(browser, base_url):
    context, page = _new_page(browser, base_url)
    try:
        page.clock.install(time=datetime(2026, 12, 17, 12, tzinfo=UTC))
        page.route(
            "**/fragments/2027.html",
            lambda route: route.fulfill(status=404, body="<h1>Page not found</h1>"),
        )
        page.goto("/")
        expect(page.locator("#status")).to_contain_text("Couldn't load fragments/2027.html")
        expect(page.locator("#list article")).to_have_count(0)
        expect(page.locator("#list")).not_to_contain_text("Page not found")
    finally:
        context.close()


@pytest.mark.parametrize("width", [375, 1280])
def test_nothing_jumps_while_the_page_loads(browser, browser_name, base_url, width):
    """The first work must not move once the script and the list arrive late."""
    if browser_name != "chromium":
        pytest.skip("only Chromium reports layout shifts")
    context, page = _new_page(browser, base_url, viewport={"width": width, "height": 812})
    try:
        page.add_init_script(
            "window.shift = 0;"
            "new PerformanceObserver((list) => {"
            "  for (const entry of list.getEntries()) window.shift += entry.value;"
            "}).observe({ type: 'layout-shift', buffered: true });"
        )

        def late(route):
            time.sleep(0.3)
            route.continue_()

        page.route("**/js/home.js", late)
        page.route("**/fragments/*.html", late)
        page.goto("/")
        expect(page.locator("#list article").first).to_be_visible()
        page.wait_for_timeout(200)
        assert page.evaluate("window.shift") < 0.1  # "good" in Core Web Vitals
    finally:
        context.close()


def test_failed_list_leaves_no_blank_space(browser, base_url):
    context, page = _new_page(browser, base_url)
    try:
        page.route("**/fragments/*.html", lambda route: route.fulfill(status=404, body=""))
        page.goto("/")
        expect(page.locator("#status")).not_to_be_empty()
        expect(page.locator("#list")).not_to_have_attribute("aria-busy", "true")
        assert page.locator("#list").evaluate("el => el.offsetHeight") == 0
    finally:
        context.close()
