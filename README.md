# Public Domain Day countdown

A countdown to Public Domain Day (January 1): US works published 96 years ago
enter the US public domain that day. Each curated year gets its own page, and
the 100-year calendar shows what enters when, year by year. US only,
permanently. No tracking: no cookies, no analytics, no third-party requests.
This is a hobby project, not legal advice — check each work's sources.

## What it is

The home page counts down to the next January 1 and shows that year's works.
Every curated year has a static page at `/<year>/`, and `/calendar/` is the
next 100 Public Domain Days, built from US term rules plus queued works. US
only, permanently. No tracking (no cookies, no analytics, no third-party
requests). Not legal advice: check each work's sources.

## Run it locally

```
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
```

Then build and preview:

```
python tools/build.py && python -m http.server 8000 -d dist
```

Open `http://localhost:8000/`. Add `?tz=local` to count down to midnight in
your own time zone instead of UTC.

## Add next year's list

1. `cp data/2027.json data/2028.json`, then `vim data/2028.json`. Move
   2028's items out of `data/upcoming.json` (`vim data/upcoming.json`).
   Unknowns stay `"TODO"`; the pages hide them.
2. `python tools/validate.py` while drafting.
3. Preview: `python tools/build.py && python -m http.server 8000 -d dist`.
4. Run `python -m pytest`, then commit, push the branch, and open a PR. CI
   must pass before merging to `main`, and Cloudflare deploys `main`.

## Data format

Each year is `data/<year>.json`:

| Field | Rule |
|---|---|
| `schema` | `1` |
| `year` | Integer, equal to the file name |
| `jurisdiction` | `"US"` |
| `intro` | Optional sentence shown above the list; hidden while a TODO |
| `sources` | `https://` URLs |
| `works` | Non-empty list of works |

A work: `id` (lowercase slug), `title`, `category` (film, song, book, art,
other), `creators` (list of `{ name, role? }`), `published`, `pd_date`
(`"<year>-01-01"`), `pd_basis` (optional, explains date exceptions), `hook`,
`free` (non-empty), `protected` (list of `{ what, pd_date?, basis? }`),
`caveats`, `notes` (optional), `sources` (at least one `https://` URL). See
DESIGN.md §4 for the full model.

A work may have a `proof`: its registration and renewal in the Catalog of
Copyright Entries. Each proof image is `{ src, page, pdf_page }`: `page` is the
number printed in the catalog, `pdf_page` the position in the scanned PDF. A
`-pNNN` in a crop's file name must equal its `pdf_page`.

## Check the data

`python tools/validate.py` prints `OK years=1 works=8 upcoming=0 todos=24`
and exits 0 when the data is clean. `python tools/validate.py --strict` also
fails on any unfinished `"TODO"` field, printing `FAIL problems=N` and
exiting 1. CI runs the check on every change.

## Test

`python -m pytest -q --browser chromium` runs the full suite in Chromium:
validator, calendar rules, renderer, build, clock logic, home page, year
page, calendar and accessibility checks. CI stage 1 runs
`python -m pytest --ignore=tests/e2e`, then three parallel browser jobs
(Chromium, Firefox, WebKit). Lint and format are `ruff check .` and
`ruff format --check .`.

## Deploy

Hosted on Cloudflare Pages at `copyrightclock.pages.dev`, with no custom
domain. Build command `python3 tools/build.py`, output directory `dist`,
environment variable `SKIP_DEPENDENCY_INSTALL=true`. A daily rebuild posts to
the `CF_PAGES_DEPLOY_HOOK` deploy-hook secret, so tense, "since" dates and
the calendar window stay current. Protect `main` with pull requests and four
required checks: "Lint, validate, unit tests, build",
"Browser tests (chromium)", "Browser tests (firefox)" and
"Browser tests (webkit)". GitHub security settings: Dependabot alerts and
security updates, secret scanning with push protection, CodeQL default setup,
and private vulnerability reporting. See DESIGN.md §10.

## Privacy

No cookies, no analytics, no third-party requests. The hosting provider may
keep its own logs.

## License

Code and data are CC0 1.0 (see LICENSE). Trademarks and linked third-party
material aren't covered.
