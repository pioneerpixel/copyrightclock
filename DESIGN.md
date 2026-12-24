# Public Domain Day countdown, v2: design

Status: third draft, 2026-12-17, after two reviews. Nothing here is built yet.

The site counts down to Public Domain Day (January 1) and lists works I'm
excited about that enter the US public domain that day. Version 2 makes it
data-driven: each year's works live in a data file, and the page moves on to
the next year by itself. Nothing in the code changes from year to year. It also
adds a 100-year calendar of what enters when.

---

## 0. Decisions from the review

| Question | Decision |
|---|---|
| Show what's still protected? | **Yes, keep it.** The planned physical-copy service makes it essential: "still protected" is exactly what can't go on a disc (for example, Calloway's 1931 recording until 2032). The page shows it compactly, and only when there's something to say (§4.4). |
| Build step? | **Yes: Python 3, standard library only** (`tools/build.py`). It validates the data and renders every page as static HTML. JS only picks the year and runs the countdown (§6). |
| Hosting | **Cloudflare Pages on `*.pages.dev`**, with no custom domain, connected to a **public** GitHub repo. GitHub Pages' terms rule out the commercial copy service (§10). |
| Legacy site | Exists, but isn't referenced or migrated (§1). |
| Tests | **pytest + Playwright (Python).** No Node. Playwright tests the JS in real browsers, with a controlled clock and time zone (§7). |
| Time zone | **Midnight UTC by default**, with a link to switch to the visitor's local midnight (`?tz=local`). Nothing is stored (§5). |
| After January 1 | The list that just joined moves to a **Previous years** section on the home page. Every year also keeps its own page at `/<year>/` (§8). |
| Filling the 2027 gaps | Any research beyond a quick lookup is handed off as a separate job, with cited sources, and its output stays out of the repo for my review (§14). Hooks stay mine. |
| Other countries | **US only, permanently.** The one exception: a work shown by a source to be objectively public domain in another country. That only affects where discs may ship (§11, §15). |
| Calendar | **Yes: the next 100 Public Domain Days**, generated from US term rules plus queued works (§9). |
| CI | **Yes, always, tuned for a public repo.** A fast job (ruff, validator, unit tests, build) gates three parallel browser jobs (Chromium, Firefox, WebKit, with axe). It also has: actions pinned to commit SHAs, superseded runs cancelled, traces kept on failure, grouped Dependabot updates, a weekly link check, a daily rebuild, plus GitHub's free CodeQL and secret scanning (§12). |
| License | **CC0 1.0** for code and data (§13). |
| Enforce `--strict` before publishing? | No pre-push hook. CI is the gate: invalid data fails the build. TODOs may ship: the page hides them, and CI reports the count. A work can only be offered as a physical copy once it has no TODOs (§15). |

## 1. What exists today

This folder held nothing when the design started, and it isn't a git
repository yet. A legacy version of the site exists elsewhere. It isn't used as
a base and isn't referenced. v2 starts fresh.

## 2. Goals and non-goals

Goals:

- One data file per year. Adding next year's list means adding data only.
- The home page picks the year from the visitor's clock and rolls over by
  itself, at the exact moment, without a reload.
- Every year has a static page. A 100-year calendar shows what's coming.
- Validation fails loudly, both locally and in CI. It blocks a broken deploy.
- Static output, no accounts, no backend, no cookies. CC0 throughout. Page
  views are counted with Cloudflare Web Analytics.

Non-goals for v2: other countries; search; the physical-copy ordering flow
(designed for later in §15, not built now).

## 3. Repository layout

```
data/2027.json                one file per Public Domain Day (curated list)
data/upcoming.json            queued works for future years (calendar)
templates/base.html           page layout (string.Template)
src/css/style.css             copied to dist/css/
src/js/clock.js               pure date logic (ES module)
src/js/home.js                home page: picks the year, ticks the countdown
src/_headers                  Cloudflare Pages response headers
tools/validate.py             data validator (stdlib)
tools/rules.py                US term rules for the calendar (stdlib)
tools/render.py               HTML rendering of works and years (stdlib)
tools/build.py                validate, then write dist/ (stdlib)
tests/conftest.py             builds dist/ once, serves it, sets base_url
tests/test_validate.py
tests/test_rules.py
tests/test_render.py
tests/test_build.py
tests/e2e/test_clock.py       clock.js in real browsers
tests/e2e/test_home.py        rollover, time zones, countdown, no-JS
tests/e2e/test_pages.py       year page, calendar, accessibility, CSP
.github/workflows/ci.yml
.github/workflows/rebuild.yml daily rebuild via Cloudflare deploy hook
.github/workflows/links.yml   weekly link check
.github/dependabot.yml
pyproject.toml                pytest and ruff settings (no packaging)
requirements-dev.txt          pinned dev tools (not used by the build)
.python-version               3.13
LICENSE                       CC0 1.0
README.md
DESIGN.md
```

Built output (`dist/`, never committed):

```
index.html                    home: countdown shell, Previous years, noscript links
2027/index.html               full static page for each year
calendar/index.html           next 100 Public Domain Days
fragments/2027.html           the works list alone, fetched by home.js
data/2027.json, data/upcoming.json   raw CC0 data, for anyone to reuse
css/, js/, _headers, 404.html
```

All links are relative, so the site works the same on `copyrightclock.pages.dev`
and on Cloudflare's preview URLs.

## 4. Data model

### 4.1 One file per year

Each year is its own file because:

- That's how I work: research a year, check it against Duke's list, then it's
  done.
- A typo in next year's file can't break past years.
- History stays readable.

The `years.json` manifest from the first draft is gone: the build finds the
year files itself (`data/NNNN.json`).

### 4.2 Format: JSON

| Format | Browser | Python stdlib | Comments | Nested lists | Verdict |
|---|---|---|---|---|---|
| JSON | native | `json` | no | yes | **Chosen** |
| YAML | library | needs PyYAML | yes | yes | adds dependencies |
| TOML | library | `tomllib` (read-only) | yes | awkward for lists of tables | no real gain |
| CSV | no | `csv` | no | no | wrong shape |

Now that there's a build, the browser no longer reads the data directly, so
TOML would be possible. JSON still wins: the build stays stdlib-only, the same
files are published as reusable CC0 data, and editors and other tools handle
it well. The validator makes up for the lack of comments and the strict
commas: syntax errors come with line and column, and duplicate keys are
caught.

### 4.3 Year file

```json
{
  "schema": 1,
  "year": 2027,
  "jurisdiction": "US",
  "intro": "Optional sentence or two shown above the list.",
  "sources": ["https://cspd.law.duke.edu/publicdomainday/2027"],
  "works": [ ... ]
}
```

| Field | Required | Rule |
|---|---|---|
| `schema` | yes | `1` |
| `year` | yes | Integer, equal to the file name. |
| `jurisdiction` | yes | `"US"` |
| `intro` | no | Hidden while it's a TODO. |
| `sources` | no | Year-level `https://` URLs. |
| `works` | yes | Non-empty list. |

### 4.4 Work

```json
{
  "id": "minnie-the-moocher",
  "title": "Minnie the Moocher",
  "category": "song",
  "creators": [
    { "name": "Cab Calloway", "role": "songwriter" },
    { "name": "Clarence Gaskill", "role": "songwriter" },
    { "name": "Irving Mills", "role": "songwriter" }
  ],
  "published": 1931,
  "pd_date": "2027-01-01",
  "hook": "One line I write.",
  "free": ["The composition: music and lyrics"],
  "protected": [
    { "what": "Cab Calloway's 1931 recording", "pd_date": "2032-01-01", "basis": "17 U.S.C. 1401" }
  ],
  "caveats": [],
  "notes": [],
  "sources": ["https://cspd.law.duke.edu/publicdomainday/2027"]
}
```

| Field | Required | Rule |
|---|---|---|
| `id` | yes | Lowercase slug, unique within the file. Used as the HTML anchor. |
| `title` | yes | Non-empty string. |
| `category` | yes | `film`, `song`, `book`, `art` or `other`. The page groups works in that order. |
| `creators` | yes | Non-empty list of `{ name, role? }`. Leave `role` out rather than guess. |
| `published` | yes | Year of first publication. |
| `pd_date` | yes | `"<year>-01-01"`. |
| `pd_basis` | no | Explains a work whose date isn't `published + 96` (§4.5). |
| `hook` | yes | My one-liner. `"TODO"` until written. |
| `free` | yes | Non-empty list: what is free now. |
| `protected` | yes | List of `{ what, pd_date?, basis? }`: what is still protected. `[]` means checked, nothing to say. `[{ "what": "TODO" }]` means not checked yet. |
| `caveats` | yes | List of strings: trademarks, non-US status, versions to avoid. `[]` means checked; `["TODO"]` means not yet. |
| `notes` | no | Context that isn't a caveat. |
| `sources` | yes | At least one `https://` URL. |

**Why keep `protected`?** For a reader it's a one-line footnote. For the copy
service it's the line between what can go on a disc and what can't: a later
recording, a restored cut with a new score, a studio's trademarked monster
make-up. The page shows **Still protected** only when there's something
real to list.

**TODO convention:** any string starting with `TODO` is unfinished. The pages
hide TODO values, the validator counts them, and `--strict` fails on any.

### 4.5 The year rule and future dates

Every date the validator, the calendar and the `protected[].pd_date` fields
rely on comes from 17 U.S.C., checked on 2026-12-17:

- **Published 1927–1977:** 95 years from publication, running to the end of
  the calendar year (§§ 304, 305). A work published in year P enters on
  January 1, P + 96. (Works from 1927–1963 lasted this long only if their
  copyright was renewed. Many weren't, and are free already.)
- **Created from 1978:** life of the author plus 70 years (§ 302(a)), so an
  author who died in year D: January 1, D + 71. Works made for hire and
  anonymous or pseudonymous works: 95 years from publication or 120 from
  creation, whichever ends first (§ 302(c)).
- **Sound recordings fixed before February 15, 1972** (§ 1401(a)(2)):
  - Published 1923–1946: protected for 95 years plus 5, so January 1, P + 101.
    Calloway's 1931 recording enters on January 1, 2032.
  - Published 1947–1956: 95 years plus 15, so January 1, P + 111.
  - All others: protection ends February 15, 2067.

The validator requires `published + 96 == year` unless `pd_basis` explains
otherwise.

### 4.6 Queued works: `data/upcoming.json`

```json
{
  "schema": 1,
  "items": [
    {
      "id": "example-work",
      "title": "Example",
      "category": "film",
      "published": 1942,
      "pd_date": "2038-01-01",
      "note": "Optional short note.",
      "sources": ["https://example.org/source-that-states-the-year"]
    }
  ]
}
```

Required: `id`, `title`, `category`, `pd_date`, `sources`. Optional:
`creators`, `published`, `note`, `pd_basis`. If `published` is given,
`pd_date` must be `<published + 96>-01-01` unless `pd_basis` explains
otherwise.

When I start a year's curated list, I move that year's queued items into the
new year file. The validator fails if an upcoming item's year already has a
curated file. The file starts with no items. Research fills it (§14).

## 5. Rollover and time zones

### 5.1 Who decides the year

**The browser decides. The build doesn't.** The build renders every year's page
and fragment but never decides which year is "current". So there's no second
copy of the rollover logic to drift out of sync, and no rebuild is needed at
midnight. On the home page, `src/js/clock.js` chooses the year and
`src/js/home.js` fetches `fragments/<year>.html` and shows it.

### 5.2 UTC by default, local on request

- **Default:** January 1, 00:00 UTC. One worldwide moment, the same for
  everyone, and easy to reason about and test. Under the countdown the page
  says: *"Counting down to midnight UTC. That's 1:00 pm on January 1 where
  you are (Pacific/Auckland)."* It then offers a link: *"Count down to
  midnight in my time zone instead."*
- **`?tz=local`:** the visitor's own midnight. The link reads *"Use UTC
  instead."*
- The choice lives in the URL only. No cookies and no localStorage. A
  bookmark keeps it.
- The law says terms run "to the end of the calendar year" and names no time
  zone, so UTC is a convention, not a legal claim. The calendar page says so.

### 5.3 Home page states

`chooseView(now, years, zone)` returns `{ mode, year, target, recent }`.
Here `cur` is the current year in the chosen zone:

| When (in the chosen zone) | `mode` | Home page shows |
|---|---|---|
| Any day but Jan 1; `cur + 1` has a list | `countdown` | "Public Domain Day 2027", live countdown, zone note and toggle, the 2027 list. |
| Any day but Jan 1; no list for `cur + 1` | `countdown`, `year: null` | "Public Domain Day 2028" and the countdown to it. "The 2028 list is in progress. The works below joined the US public domain on January 1, 2027." Then the `recent` list (2027), from its fragment. With no `recent` list either: the first sentence only, and no list. |
| All of Jan 1, and `cur` has a list | `today` | "Happy Public Domain Day 2027!" "These works joined the US public domain today." The list. No countdown. |

The **Previous years** section lists every curated year at or before `cur`,
except a year being celebrated today, newest first. Each links to its own page.
On January 2, 2027 (UTC), 2027 appears in Previous years. Its list also stays
on the home page until there's a 2028 list.

Every second, the countdown is recomputed from the clock, and `chooseView` is
re-run. If the mode, year or target changed, the page re-renders, so the
midnight flip happens live.

### 5.4 Example timeline (UTC, curated years: 2027)

- **2026-12-17:** countdown to 2027, with the 2027 list.
- **2026-12-31 23:59:59Z → 00:00:00Z:** flips to "Happy Public Domain Day
  2027!" without a reload. A visitor in Los Angeles sees this at 4 pm on
  December 31, local time. With `?tz=local`, they see it at their own midnight.
- **2027-01-02:** countdown to 2028, "the 2028 list is in progress", the 2027
  list under it, and 2027 under Previous years. It stays like this all year.
- **When I add `data/2028.json`:** the home page shows the 2028 list.

## 6. Build

**Yes: `python3 tools/build.py`, standard library only** (`json`, `html`,
`string`, `pathlib`, `shutil`, `datetime`, `argparse`).

Why a build now:

- Every year and the calendar get full static pages: readable without JS,
  shareable, and indexable. That matters more with a service attached.
- The validator runs inside the build, so Cloudflare refuses to deploy bad data.
- There's one renderer, in Python. JS never builds HTML from data.
- No manifest to maintain by hand.

What it does:

1. Runs the validator. It stops with exit 1 on any problem; TODOs are allowed.
2. Writes `dist/` (§3) from `templates/base.html` and `tools/render.py`. Every
   data string is escaped with `html.escape`. Only `https://` URLs become
   links.
3. Uses "today" (UTC; `--now` overrides it for tests) only for tense and
   dated items: "joins on January 1, 2032" becomes "free since January 1,
   2032", and it sets the calendar's 100-year window. The daily rebuild (§12)
   keeps these fresh.

**Local preview:**
`python tools/build.py && python -m http.server 8000 -d dist`, then open
`http://localhost:8000/`. Python serves `.js` as `text/javascript` (checked on
this machine).

**Cloudflare:** build command `python3 tools/build.py`, output directory
`dist`. The v3 build image ships Python 3.13 and reads `.python-version`. Set
`SKIP_DEPENDENCY_INSTALL=true` so Cloudflare doesn't install anything. The
build needs nothing, and the dev tools are in `requirements-dev.txt`, which
Cloudflare doesn't look for.

## 7. Validation and tests

### 7.1 Validator (`tools/validate.py`, stdlib)

It checks:

- Year files: they parse (with line and column on error), have no duplicate or
  unknown keys, have all required fields with the right types, and their year
  matches the file name.
- Dates are exactly `YYYY-MM-DD` and real. `pd_date` follows §4.5, or there's
  a `pd_basis`. Each `protected[].pd_date` falls after the year's date.
- Every work has at least one source. Every source is an `https://` URL with
  a host.
- `id`s are well-formed and unique.
- `upcoming.json`: the same field rules, and no item for a year that already
  has a curated file.
- Proofs: the report and images exist under `src/assets/proofs/<id>/`, and
  each section's `date` and `number` appear in its transcribed `text`, so a
  mistyped date or an OCR slip fails the build instead of reaching the page.
- TODOs are counted. With `--strict`, each one is a problem.

Output: `OK years=1 works=8 upcoming=0 todos=24` (exit 0), or
`FAIL problems=N` followed by one line per problem, such as
`2027.json: works[2] (minnie-the-moocher).sources[0]: source must be an https URL`
(exit 1). Every problem is reported, not just the first.

### 7.2 Tests: pytest + Playwright

| Suite | What it proves |
|---|---|
| `test_validate.py` | Every validator check fails on a mini dataset broken one way at a time, and the real data passes. |
| `test_rules.py` | The calendar rules at every boundary: 2027, 2047/2048, 2049, 2058, 2067, 2073/2074, 2126. |
| `test_render.py` | Escaping, TODOs hidden, category order, "joins on" vs "since", https-only links. Specific output is checked on made-up works; the real data is checked only for properties any valid data has, so adding or editing works never means editing tests. |
| `test_build.py` | `dist/` has every expected file; the calendar has 100 years; a broken data file makes the build exit 1. |
| `e2e/test_clock.py` | `clock.js` functions run in the browser under several time zones. |
| `e2e/test_home.py` | Uses `page.clock`: the countdown; the flip at 23:59:59Z; UTC being independent of the visitor's zone; `?tz=local` in Pacific/Auckland and America/Los_Angeles; the January 2 state; Previous years; no-JS. |
| `e2e/test_pages.py` | The year page and calendar content; no console errors (CSP); axe-core reports no serious or critical violations in light and dark themes; 44 px targets and no sideways scrolling at 320 px. |
| `e2e/test_rollover.py` | The home page at each rollover instant and left open across it, in UTC and America/Los_Angeles; year pages match the data; internal links resolve. |

`tests/conftest.py` builds the site once per session into a temp folder, with
`--now 2026-12-17T00:00:00Z` so the output is deterministic. It serves the
folder with `http.server` on a free port and points pytest-playwright's
`base_url` there. Every e2e test installs a fixed clock first, so results
don't change with the real date.

Dev dependencies (all in `requirements-dev.txt`, pinned):

| Package | Why |
|---|---|
| pytest 9.2.0 | Your standard test runner. |
| pytest-playwright 0.10.0, playwright 1.66.0 | Real-browser tests, with clock control and time-zone emulation. Nothing else tests the JS rollover honestly. |
| axe-playwright-python 0.1.10 | Runs axe-core, the industry-standard accessibility checker, inside Playwright. A thin wrapper; maintained (last release November 2026). |
| ruff 0.17.8 | The standard Python linter and formatter. A single binary. |

## 8. Future-dated items, Previous years, year pages

- A `protected` item with a date renders under **Still protected** as:
  "Cab Calloway's 1931 recording — joins on January 1, 2032 (17 U.S.C. 1401)",
  with the date in a `<time>` element.
- From that date on, the build moves the item to **Free to use**, as "… (since
  January 1, 2032)". The daily rebuild means nobody has to edit old years.
- Each work shows its copyright's life as a three-step timeline: **Published**,
  **Copyright renewed**, **Free to use**. The exact dates come from its proof.
  A renewal appears only when the proof's verdict is `PASS`, and the catalog's
  publication date only when its year matches `published`; otherwise the
  timeline gives the year alone. On wide screens the line is drawn to scale:
  renewal in the 28th year, free after the 96th.
- Before a work's `pd_date`, its heading reads "Free to use from January 1,
  2027"; from that date on, just "Free to use".
- **Previous years:** a section on the home page, described in §5.3.
- **Year pages** at `/2027/`: "Public Domain Day 2027". The intro says the
  works "enter" the public domain before the date and "entered" after it.
- Past data files are never deleted. Fixing a factual error is fine.

## 9. The 100-year calendar (`/calendar/`)

- **Window:** the next 100 Public Domain Days from the build date. Built
  2026-12-17, it covers 2027 to 2126. The daily rebuild slides it forward.
- **Jump links:** the first year and each decade, in a bar that stays in view.
- **Dates:** January 1 isn't repeated on every line, because the note at the top
  says it. Any other date is written out.
- **Rows:** one per year, in this order:
  1. **Rule lines** from `tools/rules.py` (§4.5):
     - 2027–2073: "US works published in Y−96"
     - 2027–2047: "Sound recordings published in Y−101"
     - 2058–2067: "Sound recordings published in Y−111"
     - 2067 only: "Protection ends February 15, 2067 for all other sound recordings fixed before February 15, 1972"
     - from 2049: "Works created in 1978 or later by authors who died in Y−71"
     - from 2074: "Works made for hire, and anonymous or pseudonymous works, published in Y−96 (or 120 years after creation, if sooner)"
  2. **My list** for that year, if it exists: a link with the work count.
  3. **Dated items** from every year file's `protected` lists, such as
     "Cab Calloway's 1931 recording (Minnie the Moocher)" under 2032.
  4. **Queued works** from `upcoming.json`.
- **A note at the top:** the dates follow US law (17 U.S.C. 302–305 and 1401);
  renewal and notice rules mean many older works are free already; UTC is a
  convention; this is a guide, not legal advice.
- **Scope:** the rule lines are deliberately limited to cases that are always
  true. Edge cases (unpublished pre-1978 works, works without notice) aren't
  listed. Those become items with a `pd_basis`.

## 10. Hosting and deploy: Cloudflare Pages

**Why Cloudflare and not GitHub Pages:** GitHub Pages "is not intended for or
allowed to be used as a free web-hosting service to run your online business,
e-commerce site, or any other website that is primarily directed at either
facilitating commercial transactions…". A paid physical-copy service is
exactly that. I found no commercial-use restriction on Cloudflare's Free plan.
Its CDN terms only let it limit sites that serve *"video or a
disproportionate percentage of pictures, audio files, or other large
files"*. This site serves text and JSON, and the discs are made offline. The
Free plan allows 500 builds a month (a daily rebuild uses about 31), 20,000
files and 25 MiB per file. Cloudflare's Self-Serve Agreement has an update
taking effect 2027-01-15: read it before launching the service.

Setup (by me, once; nothing deploys until I do this):

1. Create the **public** GitHub repo `copyrightclock`. Everything is CC0, and
   public repos get unlimited Actions minutes and free security tooling. Under
   Settings → Code security, turn on:
   - Dependabot alerts and security updates
   - secret scanning with push protection
   - CodeQL "default setup" (Python and JavaScript; no workflow file needed)
   - private vulnerability reporting
2. In the Cloudflare dashboard, create a Pages project named `copyrightclock`
   (so the site is `copyrightclock.pages.dev`; Cloudflare adds a suffix if the
   name is taken), connected to the repo:
   - production branch `main`
   - build command `python3 tools/build.py`
   - output directory `dist`
   - environment variable `SKIP_DEPENDENCY_INSTALL=true`

   Git connection is a dashboard step. Use the `cf` CLI for anything else.
3. In the Pages project settings, create a deploy hook. Store its URL as the
   GitHub secret `CF_PAGES_DEPLOY_HOOK` (`gh secret set CF_PAGES_DEPLOY_HOOK`).
   Hook URLs need no other authentication, so keep it secret.
4. Protect `main` on GitHub: require pull requests, and require these checks
   to pass:
   - `Lint, validate, unit tests, build`
   - `Browser tests (chromium)`
   - `Browser tests (firefox)`
   - `Browser tests (webkit)`

   Cloudflare deploys `main`, so production only ever sees tested commits, and
   branches get Cloudflare preview URLs.
5. No custom domain: the site stays on `*.pages.dev`.

`src/_headers` sets these response headers:

- `Content-Security-Policy: default-src 'self'; script-src 'self' https://static.cloudflareinsights.com/beacon.min.js; connect-src 'self' https://cloudflareinsights.com/cdn-cgi/rum; base-uri 'none'; form-action 'none'; frame-ancestors 'none'`
- `X-Content-Type-Options: nosniff`
- `Referrer-Policy: strict-origin-when-cross-origin`
- `Access-Control-Allow-Origin: *`, only on `/data/*`, so others can reuse the
  CC0 data.

The template also carries the CSP as a `<meta>` tag, so local preview and the
tests behave like production. Both apply, so both must allow the same things.

The two Cloudflare addresses are for Web Analytics, which Cloudflare injects
into the pages: the script it loads, and where that script sends page views.
The injected tag carries only a token, so it sends to `cloudflareinsights.com`,
not to the site's own origin.

**Sharing and search.** Every page has a canonical URL, Open Graph tags and
`twitter:card`, with one image for all of them (`src/assets/og.png`, 1200×630,
text only). The build writes `sitemap.xml` and `robots.txt`; fragments and the
404 page aren't in the sitemap. The site's address is `BASE_URL` in
`tools/build.py`, the only place to change for a custom domain.

## 11. Accessibility, no-JS, scope

- Semantic structure: `<header>`, `<main>`, `<footer>`, `<nav aria-label>`.
  One `<h1>`, `<h2>` per category or calendar year, `<h3>` per work, `<h4>`
  for Free to use, Still protected and Caveats.
- `<html lang="en">`. Dates in `<time datetime>`. Link text names its
  destination.
- The countdown is `aria-hidden`. A visually hidden sentence updates once a
  minute. There's no live region, so screen readers aren't interrupted every
  second.
- Light and dark themes via `prefers-color-scheme`. AA contrast, visible
  `:focus-visible`, tabular numerals, system fonts, `rem` sizes, no animation.
- **Look:** design tokens at the top of `style.css`. The palette comes from the
  Catalog of Copyright Entries scans (yellow-green paper, brown-black ink), and
  colour carries meaning: green is free, wine is still protected, blue is a
  link. Titles and the clock use a slab serif, like the catalog.
- **Navigation** sits at the top of every page and marks the current one with
  `aria-current`. Lists end with a button to the calendar.
- **Phone first:** links and buttons are at least 44 by 44 px, and nothing
  scrolls sideways at 320 px except the calendar's jump links.
- **No jumping:** the home page holds space for what `home.js` fills in, using
  the `loading` class and `aria-busy`, so the layout stays still on a slow
  connection.
- axe-core runs in CI (§7.2).
- **No-JS:** the year pages and calendar are complete static HTML. The home
  page's `<noscript>` links to every year page and the calendar.
- **US only, permanently.** Listings, dates and the calendar follow US law
  alone. Status elsewhere appears only as a caveat line, such as "still
  protected in the EU until 2060". The exception is a work that is
  objectively public domain in another country, backed by a source. That
  matters only for where discs may ship (§15); it doesn't add other countries
  to the site.

## 12. CI and automation (GitHub Actions)

**`ci.yml`** runs on pull requests, on pushes to `main`, and on demand. It has
two stages:

1. **`Lint, validate, unit tests, build`** (one job, about a minute):
   - install `requirements-dev.txt`, with a pip cache
   - `ruff check --output-format=github .`, which puts annotations on the PR
     lines, then `ruff format --check .`
   - `python tools/validate.py`, with the result in the job summary
   - `python -m pytest --ignore=tests/e2e`
   - `python tools/build.py`
   - upload `dist/` as an artifact, kept 7 days
2. **`Browser tests (<browser>)`**: three parallel jobs (Chromium, Firefox,
   WebKit) that start only if stage 1 passes, with `fail-fast: false` so one
   browser's failure doesn't hide the others'. Each runs inside Microsoft's
   Playwright container image, then runs
   `python -m pytest tests/e2e --browser <browser> --tracing retain-on-failure`,
   and uploads `test-results/` (Playwright traces) only on failure. WebKit
   matters here: Safari's date handling is a classic source of bugs.

Tuning choices:

- **Concurrency:** a new push cancels that branch's runs that are still in
  progress.
- **No duplicate runs:** feature branches run through their pull request, not
  on every push.
- **Timeouts:** 10 minutes for stage 1 and 15 per browser job.
- **Least privilege:** `permissions: contents: read`, and checkout with
  `persist-credentials: false`.
- **SHA pinning:** every action is pinned to a full commit SHA, with the
  version in a comment. That's the OpenSSF recommendation for public repos,
  and Dependabot updates the pins.
- **Browsers come from the image:** installing their system packages on the
  runner stalled on slow Ubuntu mirrors and hit the job timeout. The image is
  pinned by version and digest, and its version must match the `playwright`
  pin in `requirements-dev.txt`; `tests/test_ci.py` checks that. Dependabot
  doesn't update the image, so a Playwright bump means editing `ci.yml` too.

**`rebuild.yml`:** a daily cron at 00:05 UTC, plus manual runs. It POSTs to
`CF_PAGES_DEPLOY_HOOK`, so tense, "since" dates and the calendar window stay
current. It has no permissions, and secrets are never exposed to pull requests
from forks. GitHub pauses scheduled workflows after 60 days with no repo
activity. If that happens, the home page's JS rollover still works. Only the
static wording ages until the next push, and a yearly data commit wakes it.

**`links.yml`:** weekly, plus manual runs. lychee checks every URL in
`data/*.json`. It's kept out of PR CI because external sites are flaky.

**`dependabot.yml`:** weekly updates for `pip` and `github-actions`, each
grouped into one PR, to keep the noise down.

**GitHub-side** (settings, not files): CodeQL default setup, secret scanning
with push protection, Dependabot alerts, and branch protection (§10).

## 13. License: CC0 1.0

`LICENSE` is the official CC0 1.0 legal code, downloaded from
creativecommons.org (SHA-256
`a2010f343487d3f7618affe54f789f5487602331c0a8d03f49e9a7c547cf0499`). It covers
code and data. The README says so, and that trademarks and third-party
material (such as source links) aren't covered.

## 14. Research handoffs (filling data gaps)

The 2027 file has 24 TODOs: 8 hooks (mine to write), and the protected,
caveats and intro fields (researchable). Anything beyond a quick lookup is
handed off as a separate research job. The prompts and results stay outside the
repo:

- It writes to a git-ignored folder, never to `data/`.
- Every claim comes as: claim | verbatim quote | URL. Anything else is labeled
  INFERRED or NOT FOUND.
- I review it and copy what holds up into the data myself.

The jobs:

1. **2027 gaps:**
   - what's still protected and the caveats for each of the 8 works (studio
     trademarks, later restorations and scores, non-US status of the two
     paintings, a 1931 recording of "As Time Goes By");
   - who else is credited on *Boners*.
2. **Queue for the calendar:** notable US works for 2028–2037, in batches of a
   decade. Each needs a source that states the publication year. This is how
   "the next 100 years" fills up over time.

## 15. Later: physical copies (not in v2)

Notes so the v2 data model doesn't block the service:

- **Eligibility:** a work is offered only when `protected` and `caveats` are
  fully researched (no TODOs) and the category suits a disc (film first). A
  `copy` block per work (format, master source, notes) comes later. The
  validator will reject unknown fields until it's designed.
- **Masters:** use copies that are themselves public domain. A modern
  restoration can add new copyrightable material: a new score, new footage,
  subtitles, menus.
- **Packaging:** no studio trademarks or logos (such as Universal's monster
  likenesses used as branding).
- **Shipping:** US addresses only, permanently. The exception is a work shown
  by a source to be objectively public domain in the destination country (for
  example, because every creator died long enough ago that every relevant
  term there has run). The future `copy` block gets `ship_to`, defaulting to
  `["US"]`; any other entry needs its own source. Dalí, for example, stays
  US-only: he's protected in the EU until 2060.
- **Ordering:** a third-party checkout (such as payment links) keeps the site
  backend-free. Discs are made offline with devede_ng. Before launch, get the
  terms reviewed by someone qualified.

## 16. Keep, change, archive

- Nothing existing is kept. The legacy site is ignored.
- Superseded files move to `attic/<what>-<date>/` via `git mv`, with a line in
  `attic/README.md`. Nothing is deleted outright.
- Past years' data stays in `data/`: the year pages read it.

## 17. Yearly workflow

1. `cp data/2027.json data/2028.json`, then `vim data/2028.json`. Move 2028's
   items out of `data/upcoming.json` (`vim data/upcoming.json`).
2. `python tools/validate.py` while drafting.
3. Preview: `python tools/build.py && python -m http.server 8000 -d dist`.
4. Run `python -m pytest`, then commit, push the branch, and open a PR. CI
   must pass before merging to `main`, and Cloudflare deploys `main`.

## 18. Open questions

None: everything is decided in §0.
