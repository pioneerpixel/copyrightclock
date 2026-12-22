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


def crop_page(image: str, entry_page: object) -> object:
    """The page a crop shows: its filename's -pNNN, else the proof entry's page."""
    named = re.search(r"-p(\d+)\.png$", image)
    return int(named[1]) if named else entry_page


def render_proof(work: dict) -> str:
    """Render one work's proof as a collapsible <details>, or '' when absent."""
    proof = work.get("proof")
    if type(proof) is not dict:
        return ""
    verdict = proof.get("verdict")
    if verdict == "PASS":
        ren = proof.get("renewal")
        number = ren.get("number", "") if type(ren) is dict else ""
        date = ren.get("date", "") if type(ren) is dict else ""
        summary = f"Copyright proof: renewed {number} ({date})"
    elif verdict == "PENDING":
        summary = "Copyright proof: pending"
    elif verdict == "NOT RENEWED":
        summary = "Copyright proof: not renewed"
    else:
        return ""
    parts = [f'<details class="proof"><summary>{esc(summary)}</summary>']
    for section in ("registration", "renewal"):
        entry = proof.get(section)
        if type(entry) is not dict:
            continue
        label = section.capitalize()
        parts.append("<dl>")
        parts.append(f"<dt>{esc(label)} number</dt><dd>{esc(entry.get('number', ''))}</dd>")
        parts.append(f"<dt>{esc(label)} date</dt><dd>{esc(entry.get('date', ''))}</dd>")
        parts.append(f"<dt>{esc(label)} claimant</dt><dd>{esc(entry.get('claimant', ''))}</dd>")
        if section == "renewal":
            parts.append(f"<dt>{esc(label)} basis</dt><dd>{esc(entry.get('basis', ''))}</dd>")
        cce_text = f"{entry.get('volume', '')}, p. {entry.get('page', '')}"
        parts.append(f"<dt>Catalog of Copyright Entries</dt><dd>{esc(cce_text)}</dd>")
        parts.append("</dl>")
        for image in entry.get("images", []):
            if type(image) is not str:
                continue
            size = png_size(image)
            width = f' width="{size[0]}"' if size else ""
            height = f' height="{size[1]}"' if size else ""
            parts.append("<figure>")
            parts.append(
                f'<img src="{esc(image)}" loading="lazy" decoding="async"{width}{height} '
                f'alt="{esc(entry.get("text", ""))}">'
            )
            page = crop_page(image, entry.get("page", ""))
            parts.append(f"<figcaption>{esc(label)}, page {esc(page)}</figcaption>")
            parts.append("</figure>")
    parts.append(f'<p><a href="{esc(proof.get("report", ""))}">Full proof report</a></p></details>')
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


def render_work(work: dict, today: str) -> str:
    """Render one work as an <article>, skipping TODOs and empty blocks."""
    parts: list[str] = []
    parts.append(f'<article class="work" id="{esc(work["id"])}">')
    parts.append(f"<h3>{esc(work['title'])}</h3>")
    groups = _creator_groups(work.get("creators", []))
    parts.append(f'<p class="creators">{" · ".join(groups)} · {esc(work["published"])}</p>')
    hook = work.get("hook")
    if isinstance(hook, str) and not is_todo(hook):
        parts.append(f'<p class="hook">{esc(hook)}</p>')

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
    if free_items:
        pd_date = work.get("pd_date")
        if isinstance(pd_date, str) and today < pd_date:
            heading = f"Free to use from {time_tag(pd_date)}"
        else:
            heading = "Free to use"
        parts.append(f'<h4>{heading}</h4><ul class="free">')
        for item in free_items:
            parts.append(f"<li>{item}</li>")
        parts.append("</ul>")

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

    parts.append("</article>")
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
