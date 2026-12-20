"""Browser tests for src/js/home.js.

Every test installs a fixed clock before going to a URL, so the results do
not depend on the real date. Zones other than UTC use a browser context with
a matching timezone_id.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime

from playwright.sync_api import expect


def _new_page(browser, base_url, **kwargs):
    context = browser.new_context(base_url=base_url, **kwargs)
    page = context.new_page()
    return context, page


def test_before_pd_day(browser, base_url):
    context, page = _new_page(browser, base_url)
    try:
        page.clock.install(time=datetime(2026, 12, 17, 12, tzinfo=UTC))
        page.goto("/")
        expect(page.locator("h1")).to_have_text("Public Domain Day 2027")
        expect(page.locator("#list article")).to_have_count(5)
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


def test_january_2(browser, base_url):
    context, page = _new_page(browser, base_url)
    try:
        page.clock.install(time=datetime(2027, 1, 2, 9, tzinfo=UTC))
        page.goto("/")
        expect(page.locator("h1")).to_have_text("Public Domain Day 2028")
        expect(page.locator("#intro")).to_contain_text("The 2028 list is in progress.")
        link = page.get_by_role("link", name="See what joined on January 1, 2027")
        expect(link).to_have_attribute("href", "2027/")
        expect(page.locator("#previous")).to_be_visible()
        expect(page.locator("#previous")).to_contain_text("2027")
        expect(page.locator("#list article")).to_have_count(0)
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
        expect(page.locator("article.work")).to_have_count(5)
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
