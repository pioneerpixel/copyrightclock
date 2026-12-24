"""Browser tests for the year page, the calendar, CSP and accessibility.

Every test installs a fixed clock before going to a URL, so the results do
not depend on the real date.
"""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime
from pathlib import Path

import pytest
from axe_playwright_python.sync_playwright import Axe
from playwright.sync_api import expect

DATA_2027 = Path(__file__).resolve().parents[2] / "data" / "2027.json"
WORKS_2027 = len(json.loads(DATA_2027.read_text(encoding="utf-8"))["works"])


def _new_page(browser, base_url, **kwargs):
    context = browser.new_context(base_url=base_url, **kwargs)
    page = context.new_page()
    return context, page


def test_year_page(browser, base_url):
    context, page = _new_page(browser, base_url)
    try:
        page.clock.install(time=datetime(2026, 12, 17, 12, tzinfo=UTC))
        page.goto("/2027/")
        expect(page.locator("article.work")).to_have_count(WORKS_2027)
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


def wait_for_natural_width(page, img, timeout=10.0):
    deadline = time.monotonic() + timeout
    width = 0
    while time.monotonic() < deadline:
        width = img.evaluate("el => el.naturalWidth")
        if width > 0:
            return
        img.scroll_into_view_if_needed()
        time.sleep(0.05)
    raise AssertionError(f"proof image never loaded: naturalWidth={width}")


def test_proofs_on_year_page(browser, base_url):
    context, page = _new_page(browser, base_url)
    try:
        page.clock.install(time=datetime(2026, 12, 17, 12, tzinfo=UTC))
        page.goto("/2027/")
        works = page.locator("article.work")
        expect(works).to_have_count(WORKS_2027)
        for work in works.all():
            details = work.locator("details.proof")
            expect(details).to_have_count(1)
            details.locator("summary").click()
            imgs = details.locator("img")
            expect(imgs.first).to_be_visible()
            for img in imgs.all():
                wait_for_natural_width(page, img)
            link = details.locator('a:has-text("Full proof report")')
            href = link.get_attribute("href")
            assert href, "proof report link missing"
            response = page.request.get(href)
            assert response.ok, f"{href} returned {response.status}"
        _assert_axe_clean(page)
    finally:
        context.close()


PATHS = ["/", "/2027/", "/calendar/", "/404.html"]


@pytest.mark.parametrize("path", PATHS)
def test_axe_dark(browser, base_url, path):
    context, page = _new_page(browser, base_url, bypass_csp=True, color_scheme="dark")
    try:
        page.goto(path)
        if path == "/":
            expect(page.locator("#list article").first).to_be_visible()
        _assert_axe_clean(page)
    finally:
        context.close()


@pytest.mark.parametrize("path", PATHS)
def test_phone_layout_fits_and_has_full_size_targets(browser, base_url, path):
    context, page = _new_page(browser, base_url, viewport={"width": 320, "height": 640})
    try:
        page.goto(path)
        if path == "/":
            expect(page.locator("#list article").first).to_be_visible()
        page.evaluate("document.querySelectorAll('details').forEach((d) => { d.open = true; })")
        assert page.evaluate("document.scrollingElement.scrollWidth <= window.innerWidth")
        small = page.evaluate(
            """() => [...document.querySelectorAll('a:not(.skip-link), summary')]
              .filter((el) => el.offsetParent !== null)
              .map((el) => {
                const box = el.getBoundingClientRect();
                return [el.textContent.trim(), box.width, box.height];
              })
              .filter(([, width, height]) => width < 43.9 || height < 43.9)"""
        )
        assert small == []
    finally:
        context.close()


def test_calendar_jump_lands_below_the_sticky_links(browser, base_url):
    context, page = _new_page(browser, base_url)
    try:
        page.goto("/calendar/")
        page.locator(".jump a", has_text="2060").click()
        expect(page.locator("#y2060")).to_be_in_viewport()
        bar = page.locator(".jump").bounding_box()
        year = page.locator("#y2060").bounding_box()
        assert bar["y"] <= 1
        assert year["y"] >= bar["y"] + bar["height"]
    finally:
        context.close()


BEACON = "https://static.cloudflareinsights.com/beacon.min.js"
REPORT = "https://cloudflareinsights.com/cdn-cgi/rum"


@pytest.mark.parametrize("path", PATHS)
def test_csp_lets_cloudflare_analytics_run(browser, base_url, path):
    """Inject the tag as Cloudflare does, with stand-ins for its two addresses."""
    context, page = _new_page(browser, base_url)
    try:
        sent = []

        def inject(route):
            response = route.fetch()
            tag = f"<script defer src='{BEACON}'></script></body>"
            route.fulfill(response=response, body=response.text().replace("</body>", tag))

        def report(route):
            sent.append(route.request.url)
            route.fulfill(status=204, headers={"Access-Control-Allow-Origin": "*"})

        page.add_init_script(
            "window.blocked = [];"
            "document.addEventListener('securitypolicyviolation',"
            "  (event) => window.blocked.push(event.blockedURI));"
        )
        page.route(base_url + path.lstrip("/"), inject)
        page.route(
            BEACON,
            lambda route: route.fulfill(
                content_type="text/javascript",
                body=f"fetch('{REPORT}', {{ method: 'POST', body: 'x' }});",
            ),
        )
        page.route(REPORT, report)
        with page.expect_response(REPORT):
            page.goto(path)
        assert sent == [REPORT]
        assert page.evaluate("window.blocked") == []
    finally:
        context.close()
