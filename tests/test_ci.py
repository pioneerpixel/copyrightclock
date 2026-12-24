"""CI configuration tests."""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def test_playwright_image_matches_the_pinned_package():
    """The container's browsers only work with the same Playwright version."""
    requirements = (REPO / "requirements-dev.txt").read_text(encoding="utf-8")
    workflow = (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    pinned = re.findall(r"^playwright==(\S+)$", requirements, re.MULTILINE)
    images = re.findall(r"playwright/python:v([\d.]+)-", workflow)
    assert len(pinned) == 1
    assert images == pinned, "update the image tag and digest in ci.yml"
