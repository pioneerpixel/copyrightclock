"""US copyright term rule lines for the 100-year calendar.

The lines come from 17 U.S.C. 302, 304, 305 and 1401(a)(2), as summarised in
DESIGN.md §4.5: works published 1927-1977 enter the public domain 96 years
after publication; works created from 1978 run life-plus-70 (death year D:
January 1, D + 71), with works made for hire at 95 years from publication or
120 from creation, whichever ends first; pre-1972 sound recordings published
1923-1946 enter at P + 101, those published 1947-1956 at P + 111, and all
others lose protection on February 15, 2067.
"""

from __future__ import annotations


def rules_for(year: int) -> list[tuple[str, str]]:
    """Return (iso_date, text) rule lines that apply to ``year``.

    Lines appear in table order, each only when its condition holds. Every
    date is ``year-01-01`` except the final line, which is fixed at
    ``2067-02-15``. Raises ValueError for years before 2027.
    """
    if year < 2027:
        raise ValueError(f"no rules before 2027: {year}")
    lines: list[tuple[str, str]] = []
    date = f"{year}-01-01"
    if year <= 2073:
        lines.append((date, f"US works published in {year - 96}"))
    if year >= 2074:
        lines.append(
            (
                date,
                f"Works made for hire, and anonymous or pseudonymous works, "
                f"published in {year - 96} (or 120 years after creation, if sooner)",
            )
        )
    if year >= 2049:
        lines.append(
            (
                date,
                f"Works created in 1978 or later by authors who died in {year - 71}",
            )
        )
    if year <= 2047:
        lines.append((date, f"Sound recordings published in {year - 101}"))
    if 2058 <= year <= 2067:
        lines.append((date, f"Sound recordings published in {year - 111}"))
    if year == 2067:
        lines.append(
            (
                "2067-02-15",
                "Protection ends February 15, 2067 for all other sound "
                "recordings fixed before February 15, 1972",
            )
        )
    return lines
