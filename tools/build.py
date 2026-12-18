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

TEMPLATE_PATH = pathlib.Path(__file__).resolve().parent.parent / "templates" / "base.html"
SRC_PATH = pathlib.Path(__file__).resolve().parent.parent / "src"
DEFAULT_OUT = pathlib.Path(__file__).resolve().parent.parent / "dist"
DEFAULT_DATA = pathlib.Path(__file__).resolve().parent.parent / "data"
YEAR_FILE_RE = re.compile(r"^(\d{4})\.json$")
MARKER = ".dist-marker"
HOME_HEAD_EXTRA = '<script type="module" src="js/home.js"></script>'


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


def year_links(root, years):
    return "".join(f'<li><a href="{root}{year}/">{year}</a></li>' for year in reversed(years))


def render_page(template, *, title, description, root, head_extra, header, main, links):
    return template.substitute(
        title=title,
        description=description,
        root=root,
        head_extra=head_extra,
        header=header,
        main=main,
        year_links=links,
    )


def home_header():
    return "\n".join(
        [
            '<h1 id="heading">Public Domain Day</h1>',
            '<p id="countdown" class="countdown" aria-hidden="true"></p>',
            '<p id="countdown-sr" class="sr-only"></p>',
            '<p id="tz-note" class="tz-note"></p>',
            '<p><a id="tz-toggle" href="?tz=local" hidden>'
            "Count down to midnight in my time zone instead"
            "</a></p>",
            '<p id="intro" class="intro"></p>',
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
            '<div id="list"></div>',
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


def build(out_dir, data_dir, today):
    template = string.Template(TEMPLATE_PATH.read_text(encoding="utf-8"))
    years, data_by_year, intros = load_data(data_dir)
    site_config = json.dumps(
        {"years": years, "intros": {str(year): intros[year] for year in years}}
    ).replace("</", "<\\/>")

    pages = {
        "index.html": render_page(
            template,
            title="Public Domain Day countdown",
            description=(
                "Public Domain Day countdown: which US works enter the public domain"
                " on January 1, with a list for every year."
            ),
            root="",
            head_extra=HOME_HEAD_EXTRA,
            header=home_header(),
            main=home_main(years, site_config),
            links=year_links("", years),
        )
    }
    for year in years:
        data = data_by_year[year]
        intro = year_intro(data, year, today)
        header = f'<h1>Public Domain Day {year}</h1><p class="intro">{html.escape(intro)}</p>'
        data_link = (
            f'<p class="data-link">Data: <a href="../data/{year}.json">{year}.json</a> (CC0)</p>'
        )
        main = render.render_year(data, today) + "\n" + data_link
        page = render_page(
            template,
            title=f"Public Domain Day {year}",
            description=f"Public Domain Day {year}: works published in {year - 96}",
            root="../",
            head_extra="",
            header=header,
            main=main,
            links=year_links("../", years),
        )
        pages[f"{year}/index.html"] = page
        pages[f"fragments/{year}.html"] = render.render_year(data, today)
    pages["404.html"] = render_page(
        template,
        title="Page not found",
        description="Page not found",
        root="/",
        head_extra="",
        header=('<h1>Page not found</h1><p><a href="/">Back to the countdown</a></p>'),
        main="",
        links=year_links("/", years),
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
