#!/usr/bin/env python3
"""Validate the copyright clock data files.

Usage: python tools/validate.py [--strict] [--data DIR]

Reads the data/NNNN.json year files and data/upcoming.json from DIR
(defaults to data/ next to this tool, found from __file__) and reports:

  OK years=N works=N upcoming=N todos=N      (exit 0)
  FAIL problems=N                            (exit 1)
  <one problem line per issue>

With --strict, every "TODO" string is also reported as a problem.
"""

import argparse
import datetime
import json
import pathlib
import re
import sys
import urllib.parse

ID_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
YEAR_FILE_RE = re.compile(r"^\d{4}\.json$")
CATEGORIES = {"film", "song", "book", "art", "other"}

YEAR_REQUIRED = ("schema", "year", "jurisdiction", "works")
YEAR_ALLOWED = {"schema", "year", "jurisdiction", "intro", "sources", "works"}

WORK_REQUIRED = (
    "id",
    "title",
    "category",
    "creators",
    "published",
    "pd_date",
    "hook",
    "free",
    "protected",
    "caveats",
    "sources",
)
WORK_ALLOWED = {
    "id",
    "title",
    "category",
    "creators",
    "published",
    "pd_date",
    "pd_basis",
    "hook",
    "free",
    "protected",
    "caveats",
    "notes",
    "proof",
    "sources",
}

CREATOR_REQUIRED = ("name",)
CREATOR_ALLOWED = {"name", "role"}

PROTECTED_REQUIRED = ("what",)
PROTECTED_ALLOWED = {"what", "pd_date", "basis"}

UPCOMING_REQUIRED = ("schema", "items")
UPCOMING_ALLOWED = {"schema", "items"}

UPCOMING_ITEM_REQUIRED = ("id", "title", "category", "pd_date", "sources")
UPCOMING_ITEM_ALLOWED = {
    "id",
    "title",
    "category",
    "creators",
    "published",
    "pd_date",
    "pd_basis",
    "note",
    "sources",
}

PROOF_REQUIRED = ("verdict", "report", "registration", "renewal")
PROOF_ALLOWED = {"verdict", "report", "registration", "renewal"}
PROOF_VERDICTS = ("PASS", "PENDING", "NOT RENEWED")

PROOF_SECTION_REQUIRED = ("number", "date", "claimant", "volume", "text", "images")
PROOF_SECTION_ALLOWED = {
    "number",
    "date",
    "claimant",
    "volume",
    "text",
    "images",
}
RENEWAL_REQUIRED = (*PROOF_SECTION_REQUIRED, "basis")
RENEWAL_ALLOWED = set(PROOF_SECTION_ALLOWED) | {"basis"}
# "page" is printed in the catalog; "pdf_page" is the position in the scanned PDF.
PROOF_IMAGE_KEYS = ("src", "page", "pdf_page")
CROP_PDF_PAGE_RE = re.compile(r"[-_]p(\d+)[^/]*$", re.IGNORECASE)


class Validator:
    def __init__(self, data_dir, strict):
        self.data_dir = pathlib.Path(data_dir)
        self.strict = strict
        self.problems = []
        self.stats = {"years": 0, "works": 0, "upcoming": 0, "todos": 0}
        self.dup_keys = {}
        self.year_file_years = set()
        self.fname = ""

    # --- problem reporting ------------------------------------------------

    def note_duplicates(self, path, obj):
        for key in self.dup_keys.pop(id(obj), []):
            self.prob(self.fname, path, f"duplicate key: {key}")

    def prob(self, fname, path, msg):
        if path:
            self.problems.append(f"{fname}: {path}: {msg}")
        else:
            self.problems.append(f"{fname}: {msg}")

    # --- parsing ----------------------------------------------------------

    def _pairs_hook(self, pairs):
        obj = {}
        seen = set()
        for key, value in pairs:
            if key in seen:
                self.dup_keys.setdefault(id(obj), []).append(key)
            else:
                seen.add(key)
            obj[key] = value
        return obj

    def parse_file(self, fname):
        try:
            text = (self.data_dir / fname).read_text(encoding="utf-8")
        except OSError:
            return None
        try:
            return json.loads(text, object_pairs_hook=self._pairs_hook)
        except json.JSONDecodeError as exc:
            self.prob(fname, "", f"invalid JSON at line {exc.lineno} column {exc.colno}: {exc.msg}")
            return None

    # --- path helpers -----------------------------------------------------

    def seg_index(self, index, item=None):
        seg = f"[{index}]"
        if isinstance(item, dict):
            item_id = item.get("id")
            if isinstance(item_id, str) and ID_RE.match(item_id):
                seg += f" ({item_id})"
        return seg

    def join_path(self, parent, seg):
        if seg.startswith("["):
            return parent + seg
        return f"{parent}.{seg}" if parent else seg

    # --- strings, dates, ids, sources -------------------------------------

    def note_string(self, path, value):
        if isinstance(value, str) and value.strip().startswith("TODO"):
            self.stats["todos"] += 1
            if self.strict:
                self.problems.append(f"{self.fname}: {path}: TODO not filled in")

    def check_string(self, path, value):
        if type(value) is not str:
            self.prob(self.fname, path, "must be a string")
            return False
        if value == "":
            self.prob(self.fname, path, "must not be empty")
        self.note_string(path, value)
        return True

    def check_date(self, path, value):
        if type(value) is not str:
            self.prob(self.fname, path, "must be a string")
            return None
        self.note_string(path, value)
        if not DATE_RE.match(value):
            self.prob(self.fname, path, f"bad date: {value}")
            return None
        try:
            return datetime.date.fromisoformat(value)
        except ValueError:
            self.prob(self.fname, path, f"bad date: {value}")
            return None

    def check_id(self, path, value, seen_ids):
        if type(value) is not str:
            self.prob(self.fname, path, "must be a string")
            return None
        self.note_string(path, value)
        if not ID_RE.match(value):
            self.prob(self.fname, path, f"bad id: {value}")
            return None
        if value in seen_ids:
            self.prob(self.fname, path, f"duplicate id: {value}")
        else:
            seen_ids.add(value)
        return value

    def check_source(self, path, value):
        if type(value) is not str:
            self.prob(self.fname, path, "must be a string")
            return
        self.note_string(path, value)
        if value == "":
            self.prob(self.fname, path, "must not be empty")
        parsed = urllib.parse.urlparse(value)
        if parsed.scheme != "https" or not parsed.netloc or any(c.isspace() for c in value):
            self.prob(self.fname, path, "source must be an https URL")

    # --- keys -------------------------------------------------------------

    def check_keys(self, path, obj, allowed, required):
        for key in obj:
            if key not in allowed:
                self.prob(self.fname, self.join_path(path, key), f"unknown field: {key}")
        for key in required:
            if key not in obj:
                self.prob(self.fname, path, f"missing field: {key}")

    # --- creators ---------------------------------------------------------

    def validate_creator(self, path, creator):
        if type(creator) is not dict:
            self.prob(self.fname, path, "must be an object")
            return
        self.note_duplicates(path, creator)
        self.check_keys(path, creator, CREATOR_ALLOWED, CREATOR_REQUIRED)
        for key, value in creator.items():
            if key not in CREATOR_ALLOWED:
                continue
            self.check_string(self.join_path(path, key), value)

    # --- protected items --------------------------------------------------

    def validate_protected_item(self, path, item, year_date):
        if type(item) is not dict:
            self.prob(self.fname, path, "must be an object")
            return
        self.note_duplicates(path, item)
        self.check_keys(path, item, PROTECTED_ALLOWED, PROTECTED_REQUIRED)
        for key, value in item.items():
            if key not in PROTECTED_ALLOWED:
                continue
            cpath = self.join_path(path, key)
            if key == "what":
                self.check_string(cpath, value)
            elif key == "pd_date":
                dated = self.check_date(cpath, value)
                if dated is not None and year_date is not None and dated <= year_date:
                    self.prob(self.fname, cpath, f"must be after {year_date.isoformat()}")
            elif key == "basis":
                self.check_string(cpath, value)

    # --- work -------------------------------------------------------------

    def validate_work(self, path, work, ref_year, year_is_int, seen_ids):
        if type(work) is not dict:
            self.prob(self.fname, path, "must be an object")
            return
        self.note_duplicates(path, work)
        self.check_keys(path, work, WORK_ALLOWED, WORK_REQUIRED)
        year_date = datetime.date(ref_year, 1, 1) if year_is_int else None
        expected_pd = f"{ref_year}-01-01" if year_is_int else None
        work_id = work.get("id") if isinstance(work.get("id"), str) else None
        for key, value in work.items():
            if key not in WORK_ALLOWED:
                continue
            wpath = self.join_path(path, key)
            if key == "id":
                self.check_id(wpath, value, seen_ids)
            elif key == "title":
                self.check_string(wpath, value)
            elif key == "category":
                if type(value) is not str:
                    self.prob(self.fname, wpath, "must be a string")
                else:
                    self.note_string(wpath, value)
                    if value not in CATEGORIES:
                        self.prob(self.fname, wpath, f"bad category: {value}")
            elif key == "creators":
                if type(value) is not list:
                    self.prob(self.fname, wpath, "must be a list")
                else:
                    if len(value) == 0:
                        self.prob(self.fname, wpath, "must not be empty")
                    for i, creator in enumerate(value):
                        cpath = self.join_path(wpath, self.seg_index(i, creator))
                        self.validate_creator(cpath, creator)
            elif key == "published":
                if type(value) is not int:
                    self.prob(self.fname, wpath, "must be an integer")
                elif year_is_int and "pd_basis" not in work and value + 96 != ref_year:
                    self.prob(
                        self.fname,
                        wpath,
                        f"published {value} does not enter in {ref_year} "
                        f"(expected {ref_year - 96}); "
                        f"add pd_basis to explain",
                    )
            elif key == "pd_date":
                dated = self.check_date(wpath, value)
                if dated is not None and year_is_int and dated.isoformat() != expected_pd:
                    self.prob(self.fname, wpath, f"pd_date must be {expected_pd}")
            elif key == "pd_basis":
                self.check_string(wpath, value)
            elif key == "hook":
                self.check_string(wpath, value)
            elif key == "free":
                if type(value) is not list:
                    self.prob(self.fname, wpath, "must be a list")
                else:
                    if len(value) == 0:
                        self.prob(self.fname, wpath, "must not be empty")
                    for i, entry in enumerate(value):
                        epath = self.join_path(wpath, self.seg_index(i))
                        if type(entry) is not str:
                            self.prob(self.fname, epath, "must be a string")
                        else:
                            self.check_string(epath, entry)
            elif key == "protected":
                if type(value) is not list:
                    self.prob(self.fname, wpath, "must be a list")
                else:
                    for i, entry in enumerate(value):
                        epath = self.join_path(wpath, self.seg_index(i))
                        self.validate_protected_item(epath, entry, year_date)
            elif key == "caveats":
                if type(value) is not list:
                    self.prob(self.fname, wpath, "must be a list")
                else:
                    for i, entry in enumerate(value):
                        epath = self.join_path(wpath, self.seg_index(i))
                        if type(entry) is not str:
                            self.prob(self.fname, epath, "must be a string")
                        else:
                            self.check_string(epath, entry)
            elif key == "notes":
                if type(value) is not list:
                    self.prob(self.fname, wpath, "must be a list")
                else:
                    for i, entry in enumerate(value):
                        epath = self.join_path(wpath, self.seg_index(i))
                        if type(entry) is not str:
                            self.prob(self.fname, epath, "must be a string")
                        else:
                            self.check_string(epath, entry)
            elif key == "sources":
                if type(value) is not list:
                    self.prob(self.fname, wpath, "must be a list")
                else:
                    if len(value) == 0:
                        self.prob(self.fname, wpath, "needs at least one source")
                    for i, entry in enumerate(value):
                        self.check_source(self.join_path(wpath, self.seg_index(i)), entry)
            elif key == "proof":
                self.validate_proof(wpath, value, work_id)

    def validate_proof(self, path, proof, work_id):
        if type(proof) is not dict:
            self.prob(self.fname, path, "must be an object")
            return
        self.note_duplicates(path, proof)
        self.check_keys(path, proof, PROOF_ALLOWED, PROOF_REQUIRED)
        for key, value in proof.items():
            if key not in PROOF_ALLOWED:
                continue
            cpath = self.join_path(path, key)
            if key == "verdict":
                if type(value) is not str or value not in PROOF_VERDICTS:
                    self.prob(self.fname, cpath, f"bad verdict: {value}")
            elif key == "report":
                self.validate_proof_path(cpath, value, work_id, "report")
            elif key in ("registration", "renewal"):
                self.validate_proof_section(cpath, value, key == "renewal", work_id)

    def validate_proof_path(self, path, value, work_id, what):
        if type(value) is not str or value == "":
            self.prob(self.fname, path, "must be a non-empty string")
            return
        if work_id is None:
            return
        prefix = f"/assets/proofs/{work_id}/"
        if not value.startswith(prefix):
            self.prob(self.fname, path, f"must start with {prefix}")
            return
        fs_path = self.data_dir.parent / "src" / value.lstrip("/")
        if not fs_path.is_file():
            self.prob(self.fname, path, f"{what} not found under src: {value.lstrip('/')}")

    def validate_proof_section(self, path, section, is_renewal, work_id):
        if type(section) is not dict:
            self.prob(self.fname, path, "must be an object")
            return
        self.note_duplicates(path, section)
        required = RENEWAL_REQUIRED if is_renewal else PROOF_SECTION_REQUIRED
        allowed = RENEWAL_ALLOWED if is_renewal else PROOF_SECTION_ALLOWED
        self.check_keys(path, section, allowed, required)
        for key, value in section.items():
            if key not in allowed:
                continue
            cpath = self.join_path(path, key)
            if key == "images":
                self.validate_proof_images(cpath, value, work_id)
            else:
                self.check_string(cpath, value)
        text = section.get("text")
        if type(text) is str:
            for key in ("date", "number"):
                value = section.get(key)
                if type(value) is str and value and value not in text:
                    self.prob(
                        self.fname,
                        self.join_path(path, "text"),
                        f"{key} {value} not found in text; check both against the scan",
                    )

    def validate_proof_images(self, path, images, work_id):
        if type(images) is not list:
            self.prob(self.fname, path, "must be a list")
            return
        if len(images) == 0:
            self.prob(self.fname, path, "must not be empty")
        for i, image in enumerate(images):
            epath = self.join_path(path, self.seg_index(i))
            if type(image) is not dict:
                self.prob(self.fname, epath, "must be an object")
                continue
            self.note_duplicates(epath, image)
            self.check_keys(epath, image, set(PROOF_IMAGE_KEYS), PROOF_IMAGE_KEYS)
            src = image.get("src")
            if "src" in image:
                self.validate_proof_path(self.join_path(epath, "src"), src, work_id, "image")
            for key in ("page", "pdf_page"):
                if key in image and (type(image[key]) is not int or image[key] < 1):
                    self.prob(self.fname, self.join_path(epath, key), "must be a positive integer")
            named = CROP_PDF_PAGE_RE.search(src) if type(src) is str else None
            pdf_page = image.get("pdf_page")
            if named and type(pdf_page) is int and pdf_page != int(named[1]):
                self.prob(self.fname, epath, f"pdf_page {pdf_page} does not match filename")

    # --- year file ---------------------------------------------------------

    def validate_year_file(self, fname, obj):
        self.fname = fname
        seen_ids = set()
        if type(obj) is not dict:
            for key in YEAR_REQUIRED:
                self.prob(fname, "", f"missing field: {key}")
            return
        self.note_duplicates("", obj)
        self.check_keys("", obj, YEAR_ALLOWED, YEAR_REQUIRED)
        fname_year = int(fname[:-5])
        year_is_int = False
        for key, value in obj.items():
            if key not in YEAR_ALLOWED:
                continue
            fpath = key
            if key == "schema":
                if type(value) is not int:
                    self.prob(self.fname, fpath, "must be an integer")
                elif value != 1:
                    self.prob(self.fname, fpath, "schema must be 1")
            elif key == "year":
                if type(value) is not int:
                    self.prob(self.fname, fpath, "must be an integer")
                else:
                    year_is_int = True
                    if value != fname_year:
                        self.prob(self.fname, fpath, f"year must be {fname_year}")
            elif key == "jurisdiction":
                self.check_string(fpath, value)
            elif key == "intro":
                self.check_string(fpath, value)
            elif key == "sources":
                if type(value) is not list:
                    self.prob(self.fname, fpath, "must be a list")
                else:
                    for i, entry in enumerate(value):
                        self.check_source(self.join_path(fpath, self.seg_index(i)), entry)
            elif key == "works":
                if type(value) is not list:
                    self.prob(self.fname, fpath, "must be a list")
                else:
                    self.stats["works"] += len(value)
                    if len(value) == 0:
                        self.prob(self.fname, fpath, "must not be empty")
                    for i, work in enumerate(value):
                        wpath = self.join_path(fpath, self.seg_index(i, work))
                        self.validate_work(wpath, work, fname_year, year_is_int, seen_ids)

    # --- upcoming item -----------------------------------------------------

    def validate_upcoming_item(self, path, item, seen_ids):
        if type(item) is not dict:
            self.prob(self.fname, path, "must be an object")
            return
        self.note_duplicates(path, item)
        self.check_keys(path, item, UPCOMING_ITEM_ALLOWED, UPCOMING_ITEM_REQUIRED)
        pub_value = None
        pub_is_int = False
        pd_dated = None
        for key, value in item.items():
            if key not in UPCOMING_ITEM_ALLOWED:
                continue
            ipath = self.join_path(path, key)
            if key == "id":
                self.check_id(ipath, value, seen_ids)
            elif key == "title":
                self.check_string(ipath, value)
            elif key == "category":
                if type(value) is not str:
                    self.prob(self.fname, ipath, "must be a string")
                else:
                    self.note_string(ipath, value)
                    if value not in CATEGORIES:
                        self.prob(self.fname, ipath, f"bad category: {value}")
            elif key == "creators":
                if type(value) is not list:
                    self.prob(self.fname, ipath, "must be a list")
                else:
                    for i, creator in enumerate(value):
                        cpath = self.join_path(ipath, self.seg_index(i, creator))
                        self.validate_creator(cpath, creator)
            elif key == "published":
                if type(value) is not int:
                    self.prob(self.fname, ipath, "must be an integer")
                else:
                    pub_value = value
                    pub_is_int = True
            elif key == "pd_date":
                pd_dated = self.check_date(ipath, value)
                if pd_dated is not None and pd_dated.year in self.year_file_years:
                    self.prob(
                        self.fname,
                        ipath,
                        f"{pd_dated.year} already has a list; "
                        f"move this item into {pd_dated.year}.json",
                    )
            elif key == "pd_basis":
                self.check_string(ipath, value)
            elif key == "note":
                self.check_string(ipath, value)
            elif key == "sources":
                if type(value) is not list:
                    self.prob(self.fname, ipath, "must be a list")
                else:
                    if len(value) == 0:
                        self.prob(self.fname, ipath, "needs at least one source")
                    for i, entry in enumerate(value):
                        self.check_source(self.join_path(ipath, self.seg_index(i)), entry)
        if pub_is_int and pd_dated is not None and "pd_basis" not in item:
            expected = f"{pub_value + 96}-01-01"
            if pd_dated.isoformat() != expected:
                self.prob(
                    self.fname,
                    self.join_path(path, "pd_date"),
                    f"pd_date {pd_dated.isoformat()} does not follow "
                    f"published {pub_value} (expected {expected}); "
                    f"add pd_basis to explain",
                )

    # --- upcoming.json -----------------------------------------------------

    def validate_upcoming(self, fname, obj):
        self.fname = fname
        seen_ids = set()
        if type(obj) is not dict:
            for key in UPCOMING_REQUIRED:
                self.prob(fname, "", f"missing field: {key}")
            return
        self.note_duplicates("", obj)
        self.check_keys("", obj, UPCOMING_ALLOWED, UPCOMING_REQUIRED)
        for key, value in obj.items():
            if key not in UPCOMING_ALLOWED:
                continue
            fpath = key
            if key == "schema":
                if type(value) is not int:
                    self.prob(self.fname, fpath, "must be an integer")
                elif value != 1:
                    self.prob(self.fname, fpath, "schema must be 1")
            elif key == "items":
                if type(value) is not list:
                    self.prob(self.fname, fpath, "must be a list")
                else:
                    self.stats["upcoming"] += len(value)
                    for i, item in enumerate(value):
                        ipath = self.join_path(fpath, self.seg_index(i, item))
                        self.validate_upcoming_item(ipath, item, seen_ids)


def validate(data_dir, strict=False):
    v = Validator(data_dir, strict)
    entries = sorted(p for p in v.data_dir.iterdir() if p.is_file() and YEAR_FILE_RE.match(p.name))
    v.stats["years"] = len(entries)
    for p in entries:
        v.year_file_years.add(int(p.stem))
        obj = v.parse_file(p.name)
        if obj is not None:
            v.validate_year_file(p.name, obj)
    if not entries:
        v.prob("data", "", "no year files")
    upcoming_path = v.data_dir / "upcoming.json"
    if not upcoming_path.is_file():
        v.prob("upcoming.json", "", "missing")
    else:
        try:
            text = upcoming_path.read_text(encoding="utf-8")
        except OSError:
            text = None
        if text is None:
            v.prob("upcoming.json", "", "missing")
        else:
            try:
                obj = json.loads(text, object_pairs_hook=v._pairs_hook)
            except json.JSONDecodeError as exc:
                v.prob(
                    "upcoming.json",
                    "",
                    f"invalid JSON at line {exc.lineno} column {exc.colno}: {exc.msg}",
                )
            else:
                v.validate_upcoming("upcoming.json", obj)
    return v.problems, v.stats


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="validate.py",
        description="Validate copyright clock data files.",
    )
    parser.add_argument("--strict", action="store_true", help="fail on any TODO string")
    parser.add_argument(
        "--data", default=None, help="data directory (default: data/ next to this tool)"
    )
    args = parser.parse_args(argv)
    if args.data is not None:
        data_dir = pathlib.Path(args.data)
    else:
        data_dir = pathlib.Path(__file__).resolve().parent.parent / "data"
    problems, stats = validate(data_dir, strict=args.strict)
    if problems:
        print(f"FAIL problems={len(problems)}")
        for problem in problems:
            print(problem)
        return 1
    print(
        f"OK years={stats['years']} works={stats['works']} "
        f"upcoming={stats['upcoming']} todos={stats['todos']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
