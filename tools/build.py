#!/usr/bin/env python3
"""Build the static Public Domain Day countdown site.

Usage: python tools/build.py [--out DIR] [--data DIR] [--now YYYY-MM-DDTHH:MM:SSZ]

Runs the validator over the data directory, then renders every page into OUT
(default dist/) from templates/base.html plus tools/render.py. Standard
library only. Exits 0 on success, 1 when validation fails, and 2 when OUT
exists, is non-empty, and lacks a .dist-marker file.
"""

from __future__ import annotations

import argparse
import datetime
import html
import json
import pathlib
import re
import shutil
import string
import sys

import render
import rules  # noqa: F401  (build.py imports validate, render and rules from its folder)
import validate

# Where the site is published. Canonical links, sharing tags, the sitemap and
# robots.txt all come from this, so a custom domain is a change to this line.
BASE_URL = "https://copyrightclock.pages.dev/"
OG_IMAGE = "assets/og.png"
TEMPLATE_PATH = pathlib.Path(__file__).resolve().parent.parent / "templates" / "base.html"
SRC_PATH = pathlib.Path(__file__).resolve().parent.parent / "src"
DEFAULT_OUT = pathlib.Path(__file__).resolve().parent.parent / "dist"
DEFAULT_DATA = pathlib.Path(__file__).resolve().parent.parent / "data"
YEAR_FILE_RE = re.compile(r"^(\d{4})\.json$")
MARKER = ".dist-marker"
HOME_HEAD_EXTRA = '<script type="module" src="js/home.js"></script>'

CALENDAR_INTRO = (
    "Dates follow US law (17 U.S.C. 302\u2013305 and 1401). "
    "Works published from 1927 to 1963 lasted this long only if their "
    "copyright was renewed, and many weren't, so they're free already. "
    "Dates are January 1 at midnight UTC by convention; the law doesn't "
    "name a time zone. This is a guide, not legal advice."
)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        prog="build.py",
        description="Build the static Public Domain Day countdown site.",
    )
    parser.add_argument("--out", default=None, help="output directory (default: dist/)")
    parser.add_argument("--data", default=None, help="data directory (default: data/)")
    parser.add_argument(
        "--now",
        default=None,
        help="current time as YYYY-MM-DDTHH:MM:SSZ (default: now in UTC)",
    )
    return parser.parse_args(argv)


def parse_now(value):
    return datetime.datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.UTC)


def is_todo_string(value):
    return isinstance(value, str) and value.strip().startswith("TODO")


def effective_intro(data):
    intro = data.get("intro")
    if isinstance(intro, str) and not is_todo_string(intro):
        return intro
    return None


def load_data(data_dir):
    year_files = sorted(
        (p for p in data_dir.iterdir() if p.is_file() and YEAR_FILE_RE.match(p.name)),
        key=lambda path: int(path.stem),
    )
    years = []
    data_by_year = {}
    intros = {}
    for path in year_files:
        year = int(path.stem)
        data = json.loads(path.read_text(encoding="utf-8"))
        years.append(year)
        data_by_year[year] = data
        intros[year] = effective_intro(data)
    return years, data_by_year, intros


def load_upcoming(data_dir: pathlib.Path) -> list[dict]:
    """Return the queued upcoming.json items (validated by the build first)."""
    path = data_dir / "upcoming.json"
    if not path.is_file():
        return []
    return json.loads(path.read_text(encoding="utf-8")).get("items", [])


def calendar_start(today: str) -> int:
    """First year of the 100-year window: today's year on January 1, else next."""
    started = datetime.date.fromisoformat(today)
    return started.year if (started.month, started.day) == (1, 1) else started.year + 1


def nav_items(root, years, current):
    """The site navigation, with the page being shown marked for everyone."""
    pages = [("home", root, "Countdown")]
    pages += [(year, f"{root}{year}/", f"{year} list") for year in reversed(years)]
    pages.append(("calendar", f"{root}calendar/", "100-year calendar"))
    items = []
    for key, href, label in pages:
        here = ' aria-current="page"' if key == current else ""
        items.append(f'<li><a href="{href}"{here}>{label}</a></li>')
    return "\n".join(items)


def next_step(root):
    """Where to go after the last work: the end of a list was a dead end."""
    return (
        f'<p class="next"><a class="button" href="{root}calendar/">'
        "See the next 100 Public Domain Days</a></p>"
    )


def sitemap(paths):
    """A sitemap of the pages at these paths under BASE_URL."""
    urls = "".join(f"<url><loc>{html.escape(BASE_URL + path)}</loc></url>\n" for path in paths)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{urls}</urlset>\n"
    )


def render_page(
    template, *, path, title, description, root, head_extra, header, main, nav, hero="hero"
):
    return template.substitute(
        url=html.escape(BASE_URL + path),
        image=html.escape(BASE_URL + OG_IMAGE),
        title=title,
        description=description,
        root=root,
        head_extra=head_extra,
        header=header,
        main=main,
        nav=nav,
        hero_class=hero,
    )


def home_header():
    return "\n".join(
        [
            '<h1 id="heading">Public Domain Day</h1>',
            '<p id="countdown" class="countdown" aria-hidden="true"></p>',
            '<p id="countdown-sr" class="sr-only"></p>',
            # The intro says what the countdown is for, so it comes before the
            # time zone details.
            '<p id="intro" class="intro"></p>',
            '<div class="tz"><p id="tz-note"></p>'
            '<p><a id="tz-toggle" class="target" href="?tz=local" hidden>'
            "Count down to midnight in my time zone instead"
            "</a></p></div>",
        ]
    )


def home_main(years, site_config):
    year_items = "".join(
        f'<li><a href="{year}/">Public Domain Day {year}</a></li>' for year in reversed(years)
    )
    noscript = (
        "<noscript><p>The countdown needs JavaScript. Every list is also a plain page:</p><ul>"
        f"{year_items}"
        '<li><a href="calendar/">The next 100 Public Domain Days</a></li>'
        "</ul></noscript>"
    )
    return "\n".join(
        [
            noscript,
            '<p id="status" role="alert"></p>',
            '<div id="list" aria-busy="true"></div>',
            next_step(""),
            '<section id="previous" aria-labelledby="previous-heading" hidden>'
            '<h2 id="previous-heading">Previous years</h2>'
            '<ul id="previous-list"></ul></section>',
            f'<script type="application/json" id="site-config">{site_config}</script>',
        ]
    )


def year_intro(data, year, today):
    intro = effective_intro(data)
    if intro is not None:
        return intro
    boundary = f"{year}-01-01"
    if today < boundary:
        return (
            f"On January 1, {year}, these US works published in {year - 96}"
            f" enter the public domain."
        )
    return (
        f"On January 1, {year}, these US works published in {year - 96} entered the public domain."
    )


def dated_prefix(iso):
    """'<time>…</time>: ' for a date that isn't January 1, else nothing.

    The year heading and the page intro already say January 1.
    """
    return "" if iso.endswith("-01-01") else f"{render.time_tag(iso)}: "


def calendar_jump(today):
    """Links to the start of the window and to each decade in it."""
    start = calendar_start(today)
    stops = [start, *(year for year in range(start + 1, start + 100) if year % 10 == 0)]
    links = "".join(f'<li><a href="#y{year}">{year}</a></li>' for year in stops)
    return f'<nav class="jump" aria-label="Jump to a year"><ul>{links}</ul></nav>'


def calendar_sections(
    data_by_year: dict[int, dict],
    upcoming_items: list[dict],
    today: str,
) -> str:
    """HTML sections for the 100-year calendar, one per year in the window."""
    start = calendar_start(today)

    # Dated protected items from every curated year file, keyed by pd_date year.
    dated: dict[int, list[tuple[str, str, str, str, str]]] = {}
    for list_year in sorted(data_by_year):
        for work in data_by_year[list_year].get("works", []):
            for prot in work.get("protected", []):
                pd = prot.get("pd_date")
                what = prot.get("what")
                if not (isinstance(pd, str) and isinstance(what, str) and not is_todo_string(what)):
                    continue
                dated.setdefault(int(pd[:4]), []).append(
                    (
                        pd,
                        what,
                        render.esc(work["title"]),
                        str(list_year),
                        render.esc(work["id"]),
                    )
                )

    # Queued upcoming items, keyed by pd_date year.
    queued: dict[int, list[dict]] = {}
    for item in upcoming_items:
        pd = item.get("pd_date")
        if isinstance(pd, str):
            queued.setdefault(int(pd[:4]), []).append(item)

    sections: list[str] = []
    for Y in range(start, start + 100):
        items: list[str] = []
        for _date_iso, text in rules.rules_for(Y):
            # The one rule that isn't January 1 names its date in its own text.
            items.append(f"<li>{render.esc(text)}</li>")
        if Y in data_by_year:
            n = len(data_by_year[Y].get("works", []))
            items.append(f'<li class="mine"><a href="../{Y}/">My list for {Y}</a> ({n} works)</li>')
        for pd, what, title, list_year, work_id in sorted(dated.get(Y, [])):
            anchor = f'<a href="../{list_year}/#{work_id}">{list_year} list</a>'
            items.append(
                f'<li class="dated">{dated_prefix(pd)}{render.esc(what)} '
                f"({title}, from the {anchor})</li>"
            )
        for item in sorted(queued.get(Y, []), key=lambda it: (it["pd_date"], it["title"])):
            bits = [
                f'<li class="queued">{dated_prefix(item["pd_date"])}',
                f"{render.esc(item['title'])}",
            ]
            if item.get("published") is not None:
                bits.append(f" ({item['published']})")
            note = item.get("note")
            if isinstance(note, str) and not is_todo_string(note):
                bits.append(f" \u2014 {render.esc(note)}")
            bits.append(f' <a href="{render.esc(item["sources"][0])}">source</a></li>')
            items.append("".join(bits))
        body = "\n".join(items)
        sections.append(
            f'<section class="pd-year" aria-labelledby="y{Y}"><h2 id="y{Y}">{Y}</h2>'
            f"<ul>\n{body}\n</ul></section>"
        )
    return "\n".join(sections)


def build(out_dir, data_dir, today):
    template = string.Template(TEMPLATE_PATH.read_text(encoding="utf-8"))
    years, data_by_year, intros = load_data(data_dir)
    upcoming_items = load_upcoming(data_dir)
    site_config = json.dumps(
        {"years": years, "intros": {str(year): intros[year] for year in years}}
    ).replace("</", "<\\/>")

    pages = {
        "index.html": render_page(
            template,
            path="",
            title="Public Domain Day countdown",
            description=(
                "Public Domain Day countdown: which US works enter the public domain"
                " on January 1, with a list for every year."
            ),
            root="",
            head_extra=HOME_HEAD_EXTRA,
            header=home_header(),
            main=home_main(years, site_config),
            nav=nav_items("", years, "home"),
            hero="hero loading",  # home.js fills it in, then drops "loading"
        )
    }
    for year in years:
        data = data_by_year[year]
        intro = year_intro(data, year, today)
        header = f'<h1>Public Domain Day {year}</h1><p class="intro">{html.escape(intro)}</p>'
        data_link = (
            f'<p class="data-link">Data: <a class="target" href="../data/{year}.json">'
            f"{year}.json</a> (CC0)</p>"
        )
        main = "\n".join([render.render_year(data, today), next_step("../"), data_link])
        page = render_page(
            template,
            path=f"{year}/",
            title=f"Public Domain Day {year}",
            description=f"Public Domain Day {year}: works published in {year - 96}",
            root="../",
            head_extra="",
            header=header,
            main=main,
            nav=nav_items("../", years, year),
        )
        pages[f"{year}/index.html"] = page
        pages[f"fragments/{year}.html"] = render.render_year(data, today)
    calendar_body = "\n".join(
        [calendar_jump(today), calendar_sections(data_by_year, upcoming_items, today)]
    )
    pages["calendar/index.html"] = render_page(
        template,
        path="calendar/",
        title="The next 100 Public Domain Days",
        description=(
            "The next 100 Public Domain Days: which works enter the US "
            "public domain, and when, under US term rules."
        ),
        root="../",
        head_extra="",
        header=(
            f'<h1>The next 100 Public Domain Days</h1><p class="intro terms">{CALENDAR_INTRO}</p>'
        ),
        main=calendar_body,
        nav=nav_items("../", years, "calendar"),
    )
    pages["404.html"] = render_page(
        template,
        path="404",  # Cloudflare Pages drops the .html
        title="Page not found",
        description="Page not found",
        root="/",
        head_extra="",
        header=(
            '<h1>Page not found</h1><p><a class="button" href="/">Back to the countdown</a></p>'
        ),
        main="",
        nav=nav_items("/", years, None),
    )

    out = pathlib.Path(out_dir)
    (out / "data").mkdir(parents=True, exist_ok=True)
    (out / "fragments").mkdir(parents=True, exist_ok=True)
    for name, content in pages.items():
        target = out / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    for year in years:
        shutil.copyfile(data_dir / f"{year}.json", out / "data" / f"{year}.json")
    shutil.copyfile(data_dir / "upcoming.json", out / "data" / "upcoming.json")
    shutil.copytree(SRC_PATH, out, dirs_exist_ok=True)
    listed = ["", *(f"{year}/" for year in reversed(years)), "calendar/"]
    (out / "sitemap.xml").write_text(sitemap(listed), encoding="utf-8")
    (out / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\n\nSitemap: {BASE_URL}sitemap.xml\n", encoding="utf-8"
    )
    (out / MARKER).write_text("", encoding="utf-8")
    return len(years)


def main(argv=None):
    args = parse_args(argv)
    out_dir = pathlib.Path(args.out) if args.out is not None else DEFAULT_OUT
    data_dir = pathlib.Path(args.data) if args.data is not None else DEFAULT_DATA
    if args.now is not None:
        now = parse_now(args.now)
    else:
        now = datetime.datetime.now(datetime.UTC)
    today = now.date().isoformat()

    problems, _stats = validate.validate(data_dir, strict=False)
    if problems:
        print(f"FAIL problems={len(problems)}")
        for problem in problems:
            print(problem)
        return 1

    out = pathlib.Path(out_dir)
    if out.is_dir() and any(out.iterdir()) and not (out / MARKER).is_file():
        print(f"refusing to overwrite {out}")
        return 2
    if out.is_dir():
        shutil.rmtree(out)
    elif out.exists():
        out.unlink()
    out.mkdir(parents=True)

    years = build(out_dir, data_dir, today)
    print(f"BUILT {out_dir} years={years}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
