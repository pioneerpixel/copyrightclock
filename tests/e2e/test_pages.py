"""Browser tests for the year page, the calendar, CSP and accessibility.

Every test installs a fixed clock before going to a URL, so the results do
not depend on the real date.
"""

from __future__ import annotations

from datetime import UTC, datetime

from axe_playwright_python.sync_playwright import Axe
from playwright.sync_api import expect


def _new_page(browser, base_url, **kwargs):
    context = browser.new_context(base_url=base_url, **kwargs)
    page = context.new_page()
    return context, page


def test_year_page(browser, base_url):
    context, page = _new_page(browser, base_url)
    try:
        page.clock.install(time=datetime(2026, 12, 17, 12, tzinfo=UTC))
        page.goto("/2027/")
        expect(page.locator("article.work")).to_have_count(8)
        expect(page.locator("body")).to_contain_text("joins on January 1, 2032")
        expect(page.locator("body")).not_to_contain_text("TODO")
        expect(page.locator('a[href="../data/2027.json"]')).to_have_text("2027.json")
    finally:
        context.close()


def test_calendar(browser, base_url):
    context, page = _new_page(browser, base_url)
    try:
        page.clock.install(time=datetime(2026, 12, 17, 12, tzinfo=UTC))
        page.goto("/calendar/")
        expect(page.locator("section.pd-year")).to_have_count(100)
        expect(page.locator("section.pd-year h2").first).to_have_text("2027")
    finally:
        context.close()


def test_no_console_errors(browser, base_url):
    context, page = _new_page(browser, base_url)
    try:
        page.clock.install(time=datetime(2026, 12, 17, 12, tzinfo=UTC))
        console_errors = []
        page_errors = []
        page.on(
            "console",
            lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
        )
        page.on("pageerror", lambda exc: page_errors.append(str(exc)))
        for path in ("/", "/2027/", "/calendar/"):
            page.goto(path)
        assert console_errors == []
        assert page_errors == []
    finally:
        context.close()


def _assert_axe_clean(page):
    results = Axe().run(page)
    violations = [
        violation
        for violation in results.response["violations"]
        if violation["impact"] in ("serious", "critical")
    ]
    assert not violations, results.generate_report()


def test_axe_home(browser, base_url):
    context, page = _new_page(browser, base_url, bypass_csp=True)
    try:
        page.clock.install(time=datetime(2026, 12, 17, 12, tzinfo=UTC))
        page.goto("/")
        _assert_axe_clean(page)
    finally:
        context.close()


def test_axe_year_page(browser, base_url):
    context, page = _new_page(browser, base_url, bypass_csp=True)
    try:
        page.clock.install(time=datetime(2026, 12, 17, 12, tzinfo=UTC))
        page.goto("/2027/")
        _assert_axe_clean(page)
    finally:
        context.close()


def test_axe_calendar(browser, base_url):
    context, page = _new_page(browser, base_url, bypass_csp=True)
    try:
        page.clock.install(time=datetime(2026, 12, 17, 12, tzinfo=UTC))
        page.goto("/calendar/")
        _assert_axe_clean(page)
    finally:
        context.close()
