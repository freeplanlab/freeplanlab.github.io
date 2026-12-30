#!/usr/bin/env python3
"""Stamp the hand-written pages that print no date of their own.

`_build/sitemap.py` dates a page by what the page itself says: a tool page prints the day its source
was read, a section page inherits the newest read date among the tools it lists, a comparison page
the newest of the two it compares. A few pages are written by hand and print no such date, so until
now they fell back to the date of the last commit that touched the file. A commit date is not
content truth: commit c115840 changed the file mode of `videos.html` with zero lines added or
removed and moved its lastmod by a day, and any unrelated commit that happens to touch the file
does the same.

This script keeps the honest answer instead. For each of those pages it stores a sha256 of the
file's bytes next to the day that content last changed, in `data/lastmod.json`. The consequences are
the point:

- a rebuild cannot move a date, because rebuilding does not change the bytes;
- a file-mode change cannot move a date, because the hash covers the bytes and not the mode;
- an unrelated commit cannot move a date, because no git date is consulted at all;
- a real edit to a page moves a date only when the stamp is moved with it.

    python3 _build/stamp_lastmod.py            # stamp every page whose bytes changed, dated today
    python3 _build/stamp_lastmod.py --check    # fail if a page changed without its stamp moving
    python3 _build/stamp_lastmod.py --date 2026-12-30 --only videos.html   # seed a first stamp

Commit `data/lastmod.json` in the same commit as the page it describes. If a page changes and the
stamp does not, the sitemap keeps the older recorded date (it never claims a change that did not
happen) and prints a warning, and `--check` fails, so the omission is loud rather than silent.
"""
import argparse
import datetime
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
STORE = os.path.join(ROOT, "data", "lastmod.json")

# The hand-written pages that print no date of their own, and are therefore the only pages the
# sitemap used to date from a commit. Every other page keeps the date it prints or inherits.
PAGES = (
    "videos.html",
    "trends.html",
    "ask.html",
    "whats-new.html",
    "how-we-check.html",
)

README = (
    "Lastmod stamps for the hand-written pages that print no date of their own. "
    "sha256 is of the page's bytes; date is the day that content last changed. "
    "Maintained by _build/stamp_lastmod.py - do not edit by hand."
)


def path_of(page):
    return os.path.join(ROOT, page)


def digest(path):
    """sha256 of the file's bytes. Mode, timestamps and commit history are deliberately not part
    of it: only what a reader would see."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load():
    if not os.path.exists(STORE):
        return {}
    with open(STORE, encoding="utf-8") as f:
        data = json.load(f)
    return data.get("pages", {})


def save(pages):
    out = {"_readme": README, "pages": {k: pages[k] for k in sorted(pages)}}
    with open(STORE, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
        f.write("\n")


def recorded_date(page):
    """The day this page's content last changed, or None when it carries no stamp yet."""
    record = load().get(page)
    if not record:
        return None
    try:
        return datetime.date.fromisoformat(record["date"])
    except (KeyError, ValueError):
        return None


def drift(page):
    """None when the page is stamped and unchanged, else a sentence saying what is wrong."""
    record = load().get(page)
    if not record:
        return "%s has no lastmod stamp; run python3 _build/stamp_lastmod.py" % page
    if record.get("sha256") != digest(path_of(page)):
        return (
            "%s changed since its lastmod stamp (%s); run python3 _build/stamp_lastmod.py and "
            "commit data/lastmod.json with the page" % (page, record.get("date"))
        )
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(description="Stamp lastmod for the hand-written pages.")
    ap.add_argument("--check", action="store_true", help="fail when a page changed without its stamp")
    ap.add_argument("--date", help="stamp the pages being written with this day (yyyy-mm-dd), for seeding")
    ap.add_argument("--only", action="append", default=[], help="limit to this page (repeatable)")
    args = ap.parse_args(argv)

    if args.only:
        unknown = [p for p in args.only if p not in PAGES]
        if unknown:
            print("FAIL: not a stamped page: " + ", ".join(unknown), file=sys.stderr)
            print("stamped pages: " + ", ".join(PAGES), file=sys.stderr)
            return 2
    pages = [p for p in PAGES if not args.only or p in args.only]

    if args.check:
        problems = [d for d in (drift(p) for p in pages) if d]
        if problems:
            print("FAIL")
            for p in problems:
                print("  " + p)
            return 1
        print("OK: %d hand-written pages match their lastmod stamps" % len(pages))
        return 0

    if args.date:
        try:
            day = datetime.date.fromisoformat(args.date).isoformat()
        except ValueError:
            print("FAIL: --date wants yyyy-mm-dd", file=sys.stderr)
            return 2
    else:
        day = datetime.date.today().isoformat()

    records = load()
    moved = []
    for page in pages:
        d = digest(path_of(page))
        record = records.get(page) or {}
        if args.date:
            if record.get("sha256") == d and record.get("date") == day:
                continue
        elif record.get("sha256") == d:
            continue
        records[page] = {"sha256": d, "date": day}
        moved.append((page, record.get("date") or "(none)", day))

    if not moved:
        print("no page changed; every stamp still matches")
        return 0

    save(records)
    for page, before, after in moved:
        print("stamped %s: %s -> %s" % (page, before, after))
    print("wrote " + os.path.relpath(STORE, ROOT) + "; commit it with the page it describes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
