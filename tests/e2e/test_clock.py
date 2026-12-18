"""Browser tests for src/js/clock.js.

Every test opens /404.html (so the page has an origin), then evaluates
clock.js in the page and compares plain return values. Zone-dependent
tests create a browser context with a matching timezone_id.
"""

from __future__ import annotations

import json

_YEARS_2027 = [2027]
_YEARS_2027_2028 = [2027, 2028]


def choose_view(page, iso, years, zone):
    script = (
        "(async (iso) => {"
        "  const c = await import('/js/clock.js');"
        "  const now = new Date(iso + 'Z');"
        "  const view = c.chooseView(now, " + json.dumps(years) + ", " + json.dumps(zone) + ");"
        "  return {"
        "    mode: view.mode,"
        "    year: view.year,"
        "    target: view.target ? view.target.toISOString() : null,"
        "    recent: view.recent,"
        "  };"
        "})(" + json.dumps(iso) + ");"
    )
    return page.evaluate(script)


def previous_years(page, iso, years, zone):
    script = (
        "(async (iso) => {"
        "  const c = await import('/js/clock.js');"
        "  const now = new Date(iso + 'Z');"
        "  return c.previousYears(now, " + json.dumps(years) + ", " + json.dumps(zone) + ");"
        "})(" + json.dumps(iso) + ");"
    )
    return page.evaluate(script)


def time_left(page, iso):
    script = (
        "(async (iso) => {"
        "  const c = await import('/js/clock.js');"
        "  const now = new Date(iso + 'Z');"
        "  return c.timeLeft(now, c.pdDay(2027, 'utc'));"
        "})(" + json.dumps(iso) + ");"
    )
    return page.evaluate(script)


def format_countdown(page, t):
    script = (
        "(async () => {"
        "  const c = await import('/js/clock.js');"
        "  return c.formatCountdown(" + json.dumps(t) + ");"
        "})();"
    )
    return page.evaluate(script)


def format_countdown_spoken(page, t):
    script = (
        "(async () => {"
        "  const c = await import('/js/clock.js');"
        "  return c.formatCountdownSpoken(" + json.dumps(t) + ");"
        "})();"
    )
    return page.evaluate(script)


def misc(page):
    script = (
        "(async () => {"
        "  const c = await import('/js/clock.js');"
        "  return {"
        "    local: c.parseZone('?tz=local'),"
        "    empty: c.parseZone(''),"
        "    paris: c.parseZone('?tz=Europe/Paris'),"
        "    published: c.publishedYearFor(2027),"
        "  };"
        "})();"
    )
    return page.evaluate(script)


def test_countdown_before_pd_day(browser, base_url):
    context = browser.new_context(base_url=base_url)
    page = context.new_page()
    page.goto("/404.html")
    view = choose_view(page, "2026-12-17T12:00:00", _YEARS_2027, "utc")
    context.close()
    assert view == {
        "mode": "countdown",
        "year": 2027,
        "target": "2027-01-01T00:00:00.000Z",
        "recent": None,
    }


def test_one_minute_before_pd_day(browser, base_url):
    context = browser.new_context(base_url=base_url)
    page = context.new_page()
    page.goto("/404.html")
    view = choose_view(page, "2026-12-31T23:59:59", _YEARS_2027, "utc")
    context.close()
    assert view == {
        "mode": "countdown",
        "year": 2027,
        "target": "2027-01-01T00:00:00.000Z",
        "recent": None,
    }


def test_pd_day_utc(browser, base_url):
    context = browser.new_context(base_url=base_url)
    page = context.new_page()
    page.goto("/404.html")
    view = choose_view(page, "2027-01-01T00:00:00", _YEARS_2027, "utc")
    context.close()
    assert view == {
        "mode": "today",
        "year": 2027,
        "target": None,
        "recent": 2027,
    }


def test_end_of_pd_day_utc(browser, base_url):
    context = browser.new_context(base_url=base_url)
    page = context.new_page()
    page.goto("/404.html")
    view = choose_view(page, "2027-01-01T23:59:59", _YEARS_2027, "utc")
    context.close()
    assert view == {
        "mode": "today",
        "year": 2027,
        "target": None,
        "recent": 2027,
    }


def test_day_after_pd_day(browser, base_url):
    context = browser.new_context(base_url=base_url)
    page = context.new_page()
    page.goto("/404.html")
    view = choose_view(page, "2027-01-02T00:00:00", _YEARS_2027, "utc")
    context.close()
    assert view == {
        "mode": "countdown",
        "year": None,
        "target": "2028-01-01T00:00:00.000Z",
        "recent": 2027,
    }


def test_countdown_to_2028(browser, base_url):
    context = browser.new_context(base_url=base_url)
    page = context.new_page()
    page.goto("/404.html")
    view = choose_view(page, "2027-06-01T00:00:00", _YEARS_2027_2028, "utc")
    context.close()
    assert view == {
        "mode": "countdown",
        "year": 2028,
        "target": "2028-01-01T00:00:00.000Z",
        "recent": 2027,
    }


def test_no_years_at_all(browser, base_url):
    context = browser.new_context(base_url=base_url)
    page = context.new_page()
    page.goto("/404.html")
    view = choose_view(page, "2027-01-01T00:00:00", [], "utc")
    context.close()
    assert view == {
        "mode": "countdown",
        "year": None,
        "target": "2028-01-01T00:00:00.000Z",
        "recent": None,
    }


def test_local_zone_in_auckland(browser, base_url):
    context = browser.new_context(base_url=base_url, timezone_id="Pacific/Auckland")
    page = context.new_page()
    page.goto("/404.html")
    local = choose_view(page, "2026-12-31T12:00:00", _YEARS_2027, "local")
    utc = choose_view(page, "2026-12-31T12:00:00", _YEARS_2027, "utc")
    context.close()
    assert local == {
        "mode": "today",
        "year": 2027,
        "target": None,
        "recent": 2027,
    }
    assert utc == {
        "mode": "countdown",
        "year": 2027,
        "target": "2027-01-01T00:00:00.000Z",
        "recent": None,
    }


def test_local_zone_in_los_angeles(browser, base_url):
    context = browser.new_context(base_url=base_url, timezone_id="America/Los_Angeles")
    page = context.new_page()
    page.goto("/404.html")
    local = choose_view(page, "2027-01-01T03:00:00", _YEARS_2027, "local")
    utc = choose_view(page, "2027-01-01T03:00:00", _YEARS_2027, "utc")
    context.close()
    assert local == {
        "mode": "countdown",
        "year": 2027,
        "target": "2027-01-01T08:00:00.000Z",
        "recent": None,
    }
    assert utc == {
        "mode": "today",
        "year": 2027,
        "target": None,
        "recent": 2027,
    }


def test_previous_years(browser, base_url):
    context = browser.new_context(base_url=base_url)
    page = context.new_page()
    page.goto("/404.html")
    assert previous_years(page, "2027-01-01T10:00:00", _YEARS_2027, "utc") == []
    assert previous_years(page, "2027-01-02T00:00:00", _YEARS_2027, "utc") == [2027]
    assert previous_years(page, "2028-06-01T00:00:00", _YEARS_2027_2028, "utc") == [
        2028,
        2027,
    ]
    context.close()


def test_time_left(browser, base_url):
    context = browser.new_context(base_url=base_url)
    page = context.new_page()
    page.goto("/404.html")
    assert time_left(page, "2026-12-31T23:59:00") == {
        "days": 0,
        "hours": 0,
        "minutes": 1,
        "seconds": 0,
    }
    assert time_left(page, "2027-01-01T00:00:01") == {
        "days": 0,
        "hours": 0,
        "minutes": 0,
        "seconds": 0,
    }
    context.close()


def test_format_countdown(browser, base_url):
    context = browser.new_context(base_url=base_url)
    page = context.new_page()
    page.goto("/404.html")
    assert format_countdown(page, {"days": 15, "hours": 6, "minutes": 12, "seconds": 9}) == (
        "15 days 06:12:09"
    )
    assert format_countdown(page, {"days": 1, "hours": 0, "minutes": 0, "seconds": 0}) == (
        "1 day 00:00:00"
    )
    context.close()


def test_format_countdown_spoken(browser, base_url):
    context = browser.new_context(base_url=base_url)
    page = context.new_page()
    page.goto("/404.html")
    assert (
        format_countdown_spoken(page, {"days": 1, "hours": 1, "minutes": 1, "seconds": 0})
        == "1 day, 1 hour, 1 minute"
    )
    assert (
        format_countdown_spoken(page, {"days": 15, "hours": 6, "minutes": 12, "seconds": 9})
        == "15 days, 6 hours, 12 minutes"
    )
    context.close()


def test_parse_zone_and_published_year(browser, base_url):
    context = browser.new_context(base_url=base_url)
    page = context.new_page()
    page.goto("/404.html")
    assert misc(page) == {
        "local": "local",
        "empty": "utc",
        "paris": "utc",
        "published": 1931,
    }
    context.close()
