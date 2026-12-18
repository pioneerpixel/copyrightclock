"""Build tests: the build writes a complete static site into OUT."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

BUILD = Path(__file__).resolve().parent.parent / "tools" / "build.py"
DATA = Path(__file__).resolve().parent.parent / "data"
NOW = "2026-12-17T00:00:00Z"

EXPECTED_FILES = [
    "index.html",
    "2027/index.html",
    "fragments/2027.html",
    "data/2027.json",
    "data/upcoming.json",
    "css/style.css",
    "_headers",
    "404.html",
    ".dist-marker",
]


def run_build(tmp_path, now=NOW, data_dir=None, extra=None):
    args = [
        sys.executable,
        str(BUILD),
        "--out",
        str(tmp_path / "out"),
        "--data",
        str(data_dir if data_dir is not None else DATA),
        "--now",
        now,
    ]
    if extra:
        args.extend(extra)
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8")


def test_build_writes_all_expected_files(tmp_path):
    result = run_build(tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.startswith(f"BUILT {tmp_path / 'out'} years=1")
    for name in EXPECTED_FILES:
        assert (tmp_path / "out" / name).is_file(), name


def test_2027_page_has_eight_works(tmp_path):
    run_build(tmp_path)
    page = (tmp_path / "out" / "2027" / "index.html").read_text(encoding="utf-8")
    assert "enter the public domain" in page
    assert page.count('<article class="work"') == 8


def test_entered_tense_after_pd_day(tmp_path):
    run_build(tmp_path, now="2027-03-01T00:00:00Z")
    page = (tmp_path / "out" / "2027" / "index.html").read_text(encoding="utf-8")
    assert "entered the public domain" in page


def test_site_config(tmp_path):
    run_build(tmp_path)
    page = (tmp_path / "out" / "index.html").read_text(encoding="utf-8")
    assert 'id="site-config"' in page
    assert '"years": [2027]' in page


def test_no_todo_in_any_html(tmp_path):
    run_build(tmp_path)
    for html_file in sorted((tmp_path / "out").rglob("*.html")):
        assert "TODO" not in html_file.read_text(encoding="utf-8"), html_file


def test_broken_data_fails_build(tmp_path):
    broken = tmp_path / "data"
    shutil.copytree(DATA, broken)
    work_file = broken / "2027.json"
    data = json.loads(work_file.read_text(encoding="utf-8"))
    del data["works"][0]["title"]
    work_file.write_text(json.dumps(data), encoding="utf-8")
    result = run_build(tmp_path, data_dir=broken)
    assert result.returncode == 1
    assert "FAIL problems=1" in result.stdout
    assert "missing field: title" in result.stdout


def test_refuses_unmarked_output_dir(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / "unrelated.txt").write_text("keep me", encoding="utf-8")
    result = run_build(tmp_path)
    assert result.returncode == 2
    assert "refusing to overwrite" in result.stdout
    assert (out / "unrelated.txt").is_file()


def test_rebuild_into_marked_output_dir(tmp_path):
    assert run_build(tmp_path).returncode == 0
    assert run_build(tmp_path).returncode == 0
    assert (tmp_path / "out" / "index.html").is_file()
