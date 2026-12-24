"""HTML rendering of works and year pages (standard library only)."""

from __future__ import annotations

import html
import pathlib
import re
import struct
from datetime import date
from urllib.parse import urlparse

CATEGORY_ORDER = ("film", "song", "book", "art", "other")
CATEGORY_LABELS = {
    "film": "Films",
    "song": "Songs",
    "book": "Books",
    "art": "Art",
    "other": "Other",
}

SRC_ROOT = pathlib.Path(__file__).resolve().parent.parent / "src"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

_MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


CCE_DATE_RE = re.compile(r"^(\d{1,2})([A-Z][a-z]{2})(\d{2})$")


def esc(s: object) -> str:
    """Escape a data string for HTML (quotes included)."""
    return html.escape(str(s), quote=True)


def is_todo(v: object) -> bool:
    """True when v is an unfinished string starting with TODO."""
    return isinstance(v, str) and v.strip().startswith("TODO")


def format_date(iso: str) -> str:
    """'2032-01-01' -> 'January 1, 2032' (no leading zero on the day)."""
    d = date.fromisoformat(iso)
    return f"{_MONTHS[d.month - 1]} {d.day}, {d.year}"


def time_tag(iso: str) -> str:
    """'<time datetime="2032-01-01">January 1, 2032</time>'."""
    return f'<time datetime="{esc(iso)}">{format_date(iso)}</time>'


def cce_date(value: object) -> str | None:
    """'16Nov31' -> '1931-11-16', or None. Every catalog year is in the 1900s."""
    match = CCE_DATE_RE.match(value) if isinstance(value, str) else None
    if match is None:
        return None
    day, short_month, short_year = match.groups()
    for number, month in enumerate(_MONTHS, start=1):
        if month.startswith(short_month):
            try:
                return date(1900 + int(short_year), number, int(day)).isoformat()
            except ValueError:
                return None
    return None


def link_label(url: str) -> str:
    """Netloc plus path, without a trailing slash."""
    parts = urlparse(url)
    return (parts.netloc + parts.path).rstrip("/")


def png_size(url_path: str) -> tuple[int, int] | None:
    """Read a PNG's real pixel size from its IHDR chunk, standard library only."""
    fs_path = SRC_ROOT / url_path.lstrip("/")
    try:
        with open(fs_path, "rb") as fh:
            if fh.read(8) != PNG_SIGNATURE:
                return None
            while True:
                length_bytes = fh.read(4)
                if len(length_bytes) < 4:
                    return None
                length = struct.unpack(">I", length_bytes)[0]
                ctype = fh.read(4)
                if ctype == b"IHDR":
                    dims = fh.read(8)
                    if len(dims) < 8:
                        return None
                    return struct.unpack(">II", dims)
                fh.seek(length + 4, 1)
    except OSError:
        return None


def render_proof(work: dict) -> str:
    """Render one work's proof as a collapsible <details>, or '' when absent."""
    proof = work.get("proof")
    if type(proof) is not dict:
        return ""
    verdict = proof.get("verdict")
    if verdict == "PASS":
        ren = proof.get("renewal")
        number = ren.get("number", "") if type(ren) is dict else ""
        # The timeline above already gives the renewal date, in plain words.
        summary = f"Copyright proof: renewal {number}"
    elif verdict == "PENDING":
        summary = "Copyright proof: pending"
    elif verdict == "NOT RENEWED":
        summary = "Copyright proof: not renewed"
    else:
        return ""
    parts = [
        f'<details class="proof"><summary>{esc(summary)}</summary>',
        '<div class="proof-parts">',
    ]
    for section in ("registration", "renewal"):
        entry = proof.get(section)
        if type(entry) is not dict:
            continue
        label = section.capitalize()
        parts.append('<div class="proof-part">')
        parts.append("<dl>")
        parts.append(f"<dt>{esc(label)} number</dt><dd>{esc(entry.get('number', ''))}</dd>")
        # The date a registration entry prints is the date of publication.
        date_label = "Publication" if section == "registration" else label
        parts.append(f"<dt>{date_label} date</dt><dd>{esc(entry.get('date', ''))}</dd>")
        parts.append(f"<dt>{esc(label)} claimant</dt><dd>{esc(entry.get('claimant', ''))}</dd>")
        if section == "renewal":
            parts.append(f"<dt>{esc(label)} basis</dt><dd>{esc(entry.get('basis', ''))}</dd>")
        images = [image for image in entry.get("images", []) if type(image) is dict]
        pages = [str(image.get("page", "")) for image in images]
        cce_text = (
            f"{entry.get('volume', '')}, {'pp.' if len(pages) > 1 else 'p.'} {', '.join(pages)}"
        )
        parts.append(f"<dt>Catalog of Copyright Entries</dt><dd>{esc(cce_text)}</dd>")
        parts.append("</dl>")
        for image in images:
            src = image.get("src", "")
            size = png_size(src)
            width = f' width="{size[0]}"' if size else ""
            height = f' height="{size[1]}"' if size else ""
            parts.append("<figure>")
            parts.append(
                f'<img src="{esc(src)}" loading="lazy" decoding="async"{width}{height} '
                f'alt="{esc(entry.get("text", ""))}">'
            )
            caption = (
                f"{label}, page {image.get('page', '')} (PDF page {image.get('pdf_page', '')})"
            )
            parts.append(f"<figcaption>{esc(caption)}</figcaption>")
            parts.append("</figure>")
        parts.append("</div>")
    parts.append("</div>")
    report = esc(proof.get("report", ""))
    parts.append(f'<p class="report"><a href="{report}">Full proof report</a></p></details>')
    return "\n".join(parts)


def _creator_groups(creators: list[dict]) -> list[str]:
    groups: dict[str | None, list[str]] = {}
    order: list[str | None] = []
    for creator in creators:
        role = creator.get("role")
        if role not in groups:
            groups[role] = []
            order.append(role)
        groups[role].append(esc(creator["name"]))
    rendered: list[str] = []
    for role in order:
        names = ", ".join(groups[role])
        if role:
            rendered.append(f"{role[:1].upper() + role[1:]}: {names}")
        else:
            rendered.append(names)
    return rendered


def term_steps(work: dict) -> list[str]:
    """The copyright steps before a work is free: published, then renewed.

    The date a catalog entry prints after the claimant is the publication
    date. It's used only when it agrees with the work's own year. A renewal is
    shown only when the proof passed.
    """
    published = esc(work["published"])
    renewed = None
    proof = work.get("proof")
    if type(proof) is dict:
        reg, ren = proof.get("registration"), proof.get("renewal")
        exact = cce_date(reg.get("date")) if type(reg) is dict else None
        if exact is not None and exact[:4] == str(work["published"]):
            published = time_tag(exact)
        if proof.get("verdict") == "PASS" and type(ren) is dict:
            renewed = cce_date(ren.get("date"))
    steps = [f"<li><b>Published</b> {published}</li>"]
    if renewed is not None:
        steps.append(f"<li><b>Copyright renewed</b> {time_tag(renewed)}</li>")
    return steps


def render_work(work: dict, today: str) -> str:
    """Render one work as an <article>, skipping TODOs and empty blocks."""
    parts: list[str] = []
    parts.append(f'<article class="work" id="{esc(work["id"])}">')
    parts.append('<div class="work-head">')
    parts.append(f"<h3>{esc(work['title'])}</h3>")
    groups = _creator_groups(work.get("creators", []))
    parts.append(f'<p class="creators">{" · ".join(groups)}</p>')
    hook = work.get("hook")
    if isinstance(hook, str) and not is_todo(hook):
        parts.append(f'<p class="hook">{esc(hook)}</p>')
    parts.append('</div><div class="work-body">')

    free_items: list[str] = []
    for item in work.get("free", []):
        if isinstance(item, str) and not is_todo(item):
            free_items.append(esc(item))
    for prot in work.get("protected", []):
        pd = prot.get("pd_date")
        if isinstance(pd, str) and pd <= today:
            what = prot.get("what")
            if isinstance(what, str) and not is_todo(what):
                free_items.append(f"{esc(what)} (since {time_tag(pd)})")
    # One timeline replaces the year, the repeated "Free to use from" block and
    # the coded dates: published, renewed, free.
    steps = term_steps(work)
    if free_items:
        pd_date = work.get("pd_date")
        if isinstance(pd_date, str) and today < pd_date:
            heading, state = f"Free to use from {time_tag(pd_date)}", "waiting"
        else:
            heading, state = "Free to use", "free-now"
        listed = "".join(f"<li>{item}</li>" for item in free_items)
        steps.append(
            f'<li class="term-end {state}"><h4>{heading}</h4><ul class="free">{listed}</ul></li>'
        )
    parts.append(f'<ol class="term steps-{len(steps)}">')
    parts.extend(steps)
    parts.append("</ol>")

    prot_items: list[str] = []
    for prot in work.get("protected", []):
        pd = prot.get("pd_date")
        if isinstance(pd, str) and pd <= today:
            continue
        what = prot.get("what")
        if not (isinstance(what, str) and not is_todo(what)):
            continue
        text = esc(what)
        if isinstance(pd, str):
            text += f' — <span class="later">joins on {time_tag(pd)}</span>'
        basis = prot.get("basis")
        if isinstance(basis, str) and basis:
            text += f' <span class="basis">({esc(basis)})</span>'
        prot_items.append(text)
    if prot_items:
        parts.append('<h4>Still protected</h4><ul class="protected">')
        for item in prot_items:
            parts.append(f"<li>{item}</li>")
        parts.append("</ul>")

    caveat_items = [
        esc(c) for c in work.get("caveats", []) if isinstance(c, str) and not is_todo(c)
    ]
    if caveat_items:
        parts.append('<h4>Caveats</h4><ul class="caveats">')
        for item in caveat_items:
            parts.append(f"<li>{item}</li>")
        parts.append("</ul>")

    for note in work.get("notes", []):
        if isinstance(note, str) and not is_todo(note):
            parts.append(f'<p class="note">{esc(note)}</p>')

    proof = render_proof(work)
    if proof:
        parts.append(proof)

    src_items: list[str] = []
    for s in work.get("sources", []):
        if isinstance(s, str) and s.startswith("https://"):
            src_items.append(f'<a href="{esc(s)}">{esc(link_label(s))}</a>')
        else:
            src_items.append(esc(str(s)))
    parts.append(f'<p class="sources">Sources: {", ".join(src_items)}</p>')

    parts.append("</div></article>")
    return "\n".join(parts)


def render_year(data: dict, today: str) -> str:
    """Render all works of a year, grouped by category in CATEGORY_ORDER."""
    works = data.get("works", [])
    sections: list[str] = []
    for cat in CATEGORY_ORDER:
        cat_works = [w for w in works if w.get("category") == cat]
        if not cat_works:
            continue
        body = "\n".join(render_work(w, today) for w in cat_works)
        sections.append(
            f'<section class="category" aria-labelledby="cat-{cat}">'
            f'<h2 id="cat-{cat}">{CATEGORY_LABELS[cat]}</h2>'
            f"\n{body}\n"
            f"</section>"
        )
    return "\n".join(sections)
