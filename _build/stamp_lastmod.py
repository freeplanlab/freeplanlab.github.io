#!/usr/bin/env python3
"""Stamp lastmod for the hand-written pages that print no date of their own.

`_build/sitemap.py` dates a page by what the page itself says: a tool page prints the day its source
was read, a section page inherits the newest read date among the tools it lists, a comparison page
the newest of the two it compares. A few pages are written by hand and print no such date, so they
used to fall back to `git log -1 --format=%cs -- <page>`: the day of the last commit that touched
the file. That answers "when was this file last committed", not "when did its content last change",
and the two only coincide by luck.

The clearest case is commit c115840, "File modes: nothing in this repo is executable": it changed
`videos.html` from mode 100755 to 100644 and left the blob at 8e46b97 on both sides, so it changed
no content at all - and it still became the newest commit touching the file, which is the commit
whose date the sitemap would use. In that instance nothing visibly moved, because the previous
content change to the page was the same day; the point is that nothing stopped it moving, and the
same holds for any commit that touches a file without changing it.

This script keeps the honest answer instead: for each of those pages it stores a sha256 of the
page's *content* next to the day that content last changed, in `data/lastmod.json`.

The hash is taken over a normalized copy of the page, so that technical changes the build makes
cannot pass for content:

  * CRLF and CR are folded to LF, so a Windows and a Linux checkout stamp the same page alike;
  * the `?v=` cache-buster on local `assets/` URLs is blanked, because `render.py` rewrites
    `design-v2.css?v=<V2_VER>` on every build and a design version is not page content;
  * the design system's `<script>` block is dropped. It is recognised by being exactly one of the
    bodies `render.py` injects, compared whole rather than by any substring, so a hand-written
    script is never mistaken for a generated one whatever selectors it uses, and a build that
    upgrades its own script (REVEAL_JS to V2_JS, or whatever comes next) is not a content change.

Nothing else is normalized: a changed word, a new card, a different date, a removed section - any
edit a reader would see - changes the hash, and that is the point.

    python3 _build/stamp_lastmod.py            # stamp every page whose content changed, dated today
    python3 _build/stamp_lastmod.py --check    # fail if a page changed without its stamp moving
    python3 _build/stamp_lastmod.py --check-history  # fail if a stamp date is not the day the content changed
    python3 _build/stamp_lastmod.py --date 2026-12-30 --seed --only videos.html   # first stamp
    python3 _build/stamp_lastmod.py --date 2026-12-20 --force --only ask.html     # deliberate override

Rules the tool enforces rather than trusts:
  * a date in the future is always refused;
  * a date earlier than the one on record is refused unless `--force` is given, so a page cannot
    drift backwards by accident;
  * `--date` on a page with no record needs `--seed`, so history is written on purpose;
  * a page that is missing, or a record with no usable sha256 or date, fails the check with a
    sentence rather than a traceback.

Commit `data/lastmod.json` in the same commit as the page it describes. If a page changes and the
stamp does not, the sitemap keeps the older recorded date (it never claims a change it cannot date)
and says so, and `--check` fails, so the omission is loud rather than silent.
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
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

# Pages the sitemap dates from something other than their own text, and so need no stamp here.
DERIVED = {
    "index.html": "the end of the range it states under the folder grid",
    "tools.html": "the newest read date among the tools it lists",
    "compare.html": "the newest read date among the tools it lists",
}

# A local asset URL's cache-buster. render.py rewrites design-v2.css?v=<V2_VER> on every build, and
# every other ?v= here is the same kind of technical stamp, so none of them is page content.
ASSET_VER = re.compile(r'((?:href|src)="(?:\.\./)?assets/[^"]*?)\?v=\d+')

SCRIPT = re.compile(r"<script\b[^>]*>.*?</script>", re.S)

# The generated script bodies this site has carried, kept verbatim so that changing the one
# render.py injects today cannot invalidate a stamp on a page the build wrote earlier. When
# render.py's script changes, append the body it used to inject to this tuple.
RETIRED = (
    "<script>\n(function(){\n  var els=document.querySelectorAll('main figure.shot,main .box,main section.guide>p,main .limits li,main .vidframe');\n  if(!('IntersectionObserver' in window)||!els.length){return}\n  var io=new IntersectionObserver(function(es){es.forEach(function(e){\n    if(e.isIntersecting){e.target.classList.add('in');io.unobserve(e.target)}})},\n    {rootMargin:'0px 0px -6% 0px',threshold:0.06});\n  els.forEach(function(e,i){e.classList.add('reveal');\n    e.style.transitionDelay=(Math.min(i,5)*45)+'ms';io.observe(e)});\n})();\n</script>",
    "<script>\n(function(){\n  var els=document.querySelectorAll('.fresh[data-checked]');\n  if(!els.length){return}\n  var now=new Date();\n  var today=Date.UTC(now.getFullYear(),now.getMonth(),now.getDate());\n  for(var i=0;i<els.length;i++){\n    var p=(els[i].getAttribute('data-checked')||'').split('-');\n    if(p.length!==3){continue}\n    var days=Math.round((today-Date.UTC(+p[0],+p[1]-1,+p[2]))/86400000);\n    els[i].textContent = days<=14 ? 'Recently checked' : (days<=30 ? 'Due for review' : 'May be outdated');\n  }\n})();\n(function(){\n  var els=document.querySelectorAll('.tnew[data-added]');\n  if(!els.length){return}\n  var now=new Date();\n  var today=Date.UTC(now.getFullYear(),now.getMonth(),now.getDate());\n  var M={January:0,February:1,March:2,April:3,May:4,June:5,July:6,August:7,September:8,October:9,November:10,December:11};\n  for(var i=0;i<els.length;i++){\n    var p=(els[i].getAttribute('data-added')||'').split(' ');\n    if(p.length!==3||M[p[1]]===undefined){continue}\n    var days=Math.round((today-Date.UTC(+p[2],M[p[1]],+p[0]))/86400000);\n    if(days<=7){els[i].style.display=''}\n  }\n})();\n(function(){\n  var els=document.querySelectorAll('main figure.shot,main .box,main section.guide>p,main .limits li,main .vidframe');\n  if(!('IntersectionObserver' in window)||!els.length){return}\n  var io=new IntersectionObserver(function(es){es.forEach(function(e){\n    if(e.isIntersecting){e.target.classList.add('in');io.unobserve(e.target)}})},\n    {rootMargin:'0px 0px -6% 0px',threshold:0.06});\n  els.forEach(function(e,i){e.classList.add('reveal');\n    e.style.transitionDelay=(Math.min(i,5)*45)+'ms';io.observe(e)});\n})();\n</script>",
)

README = (
    "Lastmod stamps for the hand-written pages that print no date of their own. sha256 is of the "
    "page's normalized content (LF line endings, asset ?v= cache-busters blanked, the build's "
    "injected script dropped); date is the day that content last changed. "
    "Maintained by _build/stamp_lastmod.py - do not edit by hand."
)

SHA = re.compile(r"^[0-9a-f]{64}$")


def path_of(page):
    return os.path.join(ROOT, page)


class StampError(Exception):
    """Something the check cannot work around, reported as a sentence rather than a traceback."""


def _load_render():
    """The build module that injects the design system script, imported where it is needed.

    render.py reads the catalogue when it loads, so it can fail on data rather than on code. That is
    the build's problem to fix, but the stamp check must say so plainly instead of dying in a
    traceback somewhere inside a hash.
    """
    try:
        import render
    except Exception as exc:  # ImportError, or any data error raised while it loads
        raise StampError(
            "cannot import _build/render.py (%s: %s). The stamp check needs the script bodies that "
            "module injects, so fix the build's data and run it again"
            % (type(exc).__name__, exc))
    return render


def _known_bodies():
    """The exact <script> bodies the build injects, plus the ones it used to inject.

    Matching is on the whole block, never on a substring, so a hand-written script that happens to
    use the same selectors is still page content and still counts when it changes. A block the build
    wrote is one of these bodies verbatim, which is why a change to the build's own script - the
    version it writes now, or a body it has retired - cannot move a stamp on a page it already
    wrote.
    """
    bodies = {normalize_body(text) for text in RETIRED}
    render = _load_render()
    for name in ("REVEAL_JS", "V2_JS"):
        text = getattr(render, name, None)
        if isinstance(text, str):
            bodies.add(normalize_body(text))
    return bodies


def normalize_body(text):
    return text.replace("\r\n", "\n").strip()


def _drop_injected(match):
    """Blank a script block the build injected, whether it is the version in the tree, a newer one
    the build just wrote, or gone altogether: none of those is a change to the page's content."""
    block = match.group(0)
    if normalize_body(block) in _known_bodies():
        return ""
    return block


def normalize(text):
    """The page as a reader sees it, with the build's technical stamps taken out."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = ASSET_VER.sub(r"\1?v=0", text)
    return SCRIPT.sub(_drop_injected, text)


def digest(path):
    """sha256 of the page's normalized content. File mode, timestamps and commit history are
    deliberately not part of it: only what a reader would see."""
    with open(path, "rb") as f:
        raw = f.read()
    return hashlib.sha256(normalize(raw.decode("utf-8", "replace")).encode("utf-8")).hexdigest()


def load():
    if not os.path.exists(STORE):
        return {}
    try:
        with open(STORE, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    pages = data.get("pages")
    return pages if isinstance(pages, dict) else {}


def save(pages):
    out = {"_readme": README, "pages": {k: pages[k] for k in sorted(pages)}}
    with open(STORE, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
        f.write("\n")


def today():
    return datetime.date.today()


def _parse_date(value):
    """A date from the record, or None when it is missing or not a date."""
    if not isinstance(value, str):
        return None
    try:
        return datetime.date.fromisoformat(value)
    except ValueError:
        return None


def recorded_date(page):
    """The day this page's content last changed, or None when it carries no usable stamp."""
    record = load().get(page)
    if not isinstance(record, dict):
        return None
    return _parse_date(record.get("date"))


def problems(page):
    """Every reason this page's stamp cannot be trusted, as sentences. Empty when it is fine."""
    record = load().get(page)
    path = path_of(page)
    if not os.path.exists(path):
        return ["%s is missing (renamed or deleted?) but still has a lastmod stamp%s; restore the "
                "page, or drop it from stamp_lastmod.PAGES and data/lastmod.json"
                % (page, " dated " + str(record.get("date")) if isinstance(record, dict) else "")]
    if not isinstance(record, dict):
        return ["%s has no lastmod stamp; run python3 _build/stamp_lastmod.py --date <day> --seed "
                "--only %s and commit data/lastmod.json with the page" % (page, page)]

    out = []
    sha = record.get("sha256")
    if not isinstance(sha, str) or not SHA.match(sha):
        out.append("%s has a missing or malformed sha256 in data/lastmod.json; re-stamp it with "
                   "python3 _build/stamp_lastmod.py --only %s" % (page, page))
    day = _parse_date(record.get("date"))
    if day is None:
        out.append("%s has a missing or malformed date in data/lastmod.json (%r); a date must read "
                   "yyyy-mm-dd" % (page, record.get("date")))
    elif day > today():
        out.append("%s carries the future date %s in data/lastmod.json; a lastmod cannot be in the "
                   "future" % (page, day.isoformat()))
    if out:
        return out

    if sha != digest(path):
        out.append("%s changed since its lastmod stamp (%s); run python3 _build/stamp_lastmod.py "
                   "and commit data/lastmod.json with the page" % (page, day.isoformat()))
    return out


def drift(page):
    """None when the page is stamped and unchanged, else the first problem, as a sentence."""
    found = problems(page)
    return found[0] if found else None


def uncovered(pages=None, printed=None, derived=None):
    """Pages the sitemap lists that would be dated from a commit instead of from their content.

    That is a page with no date of its own and no stamp, and also an exempt page whose legitimate
    source has stopped yielding a date: both would quietly go back to the commit fallback, which is
    the defect this store exists to remove, so the check names them.
    """
    if pages is None or printed is None or derived is None:
        import sitemap  # imported here: sitemap imports this module
        if pages is None:
            pages = [name for name, _ in sitemap.TOP]
        if printed is None:
            printed = sitemap.page_date
        if derived is None:
            derived = sitemap.derived_date
    found = []
    for name in pages:
        path = os.path.join(ROOT, name)
        if name in PAGES:
            continue
        if not os.path.exists(path):
            found.append("%s is listed in the sitemap but does not exist" % name)
            continue
        if name in DERIVED:
            if derived(name) is None:
                found.append("%s is exempt from a stamp because it should carry %s, but that "
                             "source yields no date; the sitemap would fall back to its last commit"
                             % (name, DERIVED[name]))
            continue
        if not printed(path):
            found.append("%s prints no date of its own and has no lastmod stamp; add it to "
                         "stamp_lastmod.PAGES and run python3 _build/stamp_lastmod.py --date <day> "
                         "--seed --only %s" % (name, name))
    return found


HISTORY_LIMIT = 60


def _git(*args):
    """Git's answer, or None when it cannot give one (no repository, no such object)."""
    try:
        return subprocess.check_output(("git", "-C", ROOT) + args, text=True,
                                       stderr=subprocess.DEVNULL)
    except (OSError, subprocess.CalledProcessError):
        return None


def _git_available():
    return _git("rev-parse", "--git-dir") is not None


def _blob_digest(rev, page):
    """sha256 of the page's normalized content at a commit, or None when the file is not there."""
    out = _git("show", "%s:%s" % (rev, page))
    if out is None:
        return None
    return hashlib.sha256(normalize(out).encode("utf-8")).hexdigest()


def history_change(page, limit=HISTORY_LIMIT):
    """(sha, day) of the last commit whose normalized content differs from its parent's.

    The stamp claims the day a reader last saw this page change. The newest commit that touched the
    file is not that day: ask.html carried 30 December for content that last moved on the 29th,
    because the commits after it only bumped a cache-buster and a file mode. Walking the history by
    normalized content, with the same normalization the stamp uses, answers the question the stamp
    is making a claim about. None when git cannot answer.
    """
    log = _git("log", "--format=%H %cs", "-n", str(limit), "--", page)
    if log is None:
        return None
    for line in log.splitlines():
        row = line.split()
        if len(row) < 2:
            continue
        sha, day = row[0], row[1]
        if _blob_digest(sha, page) != _blob_digest(sha + "^", page):
            return sha, day
    return None


def history_problems(page):
    """Every reason the stored date disagrees with the day the page's content last changed."""
    record = load().get(page)
    day = _parse_date(record.get("date")) if isinstance(record, dict) else None
    if day is None:
        return []  # problems() already names a missing or malformed date
    if not _git_available():
        return ["%s: git history is not readable here, so its stamp date %s could not be checked "
                "against the day its content last changed" % (page, day.isoformat())]
    head = _blob_digest("HEAD", page)
    if head is not None and digest(path_of(page)) != head:
        # The page is edited but not committed yet, so no commit can carry today's change. The
        # stamp was written for the working tree, and today is the only day it can honestly claim.
        if day == today():
            return []
        return ["%s is edited in the working tree but stamped %s; an uncommitted change can only "
                "be dated today (%s). Run python3 _build/stamp_lastmod.py --only %s and commit "
                "data/lastmod.json with the page"
                % (page, day.isoformat(), today().isoformat(), page)]
    change = history_change(page)
    if change is None:
        return ["%s has no commit whose content differs from its parent, so its stamp date %s "
                "cannot be checked against the day its content last changed"
                % (page, day.isoformat())]
    sha, changed_day = change
    if changed_day == day.isoformat():
        return []
    return ["%s is stamped %s but its content last changed on %s (commit %s); re-stamp it at %s "
            "with python3 _build/stamp_lastmod.py --date %s --force --only %s and commit "
            "data/lastmod.json with the sitemap"
            % (page, day.isoformat(), changed_day, sha[:7], changed_day, changed_day, page)]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Stamp lastmod for the hand-written pages.")
    ap.add_argument("--check", action="store_true", help="fail when a page changed without its stamp")
    ap.add_argument("--check-history", action="store_true",
                    help="fail when a stamp date is not the day the page's content last changed")
    ap.add_argument("--date", help="stamp the pages being written with this day (yyyy-mm-dd)")
    ap.add_argument("--seed", action="store_true", help="write a first stamp for a page with no record")
    ap.add_argument("--force", action="store_true", help="allow a date earlier than the one on record")
    ap.add_argument("--only", action="append", default=[], help="limit to this page (repeatable)")
    args = ap.parse_args(argv)

    if args.only:
        unknown = [p for p in args.only if p not in PAGES]
        if unknown:
            print("FAIL: not a stamped page: " + ", ".join(unknown), file=sys.stderr)
            print("stamped pages: " + ", ".join(PAGES), file=sys.stderr)
            return 2
    pages = [p for p in PAGES if not args.only or p in args.only]

    if args.check_history:
        found = []
        for page in pages:
            found += history_problems(page)
        if found:
            print("FAIL")
            for line in found:
                print("  " + line)
            return 1
        print("OK: every stamp date is the day its page last changed")
        return 0

    if args.check:
        try:
            _known_bodies()
        except StampError as exc:
            print("FAIL: " + str(exc), file=sys.stderr)
            return 2
        found = []
        changed = []
        for page in pages:
            here = problems(page)
            found += here
            if any(line.startswith(page + " changed since its lastmod stamp") for line in here):
                changed.append(page)
        found += uncovered()
        if found:
            print("FAIL")
            for line in found:
                print("  " + line)
            if len(pages) > 1 and len(changed) == len(pages):
                print()
                print("Every stamped page changed at once, which is almost never five content edits.")
                print("The likely cause is the design system script: if REVEAL_JS or V2_JS in")
                print("_build/render.py changed, the body these pages still carry is no longer one the")
                print("check recognises. Put the body the build used to inject into RETIRED in")
                print("_build/stamp_lastmod.py and run this check again. Do not restamp the pages: that")
                print("would record five content changes that never happened. The steps are in")
                print("_build/HAND_KEPT.md under \"When a generated script changes\".")
            return 1
        print("OK: %d hand-written pages match their lastmod stamps, and no sitemap page is "
              "left uncovered" % len(pages))
        return 0

    if args.date:
        day = _parse_date(args.date)
        if day is None:
            print("FAIL: --date wants yyyy-mm-dd", file=sys.stderr)
            return 2
    else:
        day = today()
    if day > today():
        print("FAIL: %s is in the future; a lastmod records a day that has happened"
              % day.isoformat(), file=sys.stderr)
        return 2

    try:
        _known_bodies()
    except StampError as exc:
        print("FAIL: " + str(exc), file=sys.stderr)
        return 2

    records = load()
    refused = []
    for page in pages:
        record = records.get(page)
        if not isinstance(record, dict):
            if args.date and not args.seed:
                refused.append("%s has no stamp yet; pass --seed to write its first one" % page)
                continue
        else:
            on_record = _parse_date(record.get("date"))
            if args.date and on_record and day < on_record and not args.force:
                refused.append("%s is stamped %s; %s is earlier, so this would move it backwards "
                               "(pass --force if that is really intended)"
                               % (page, on_record.isoformat(), day.isoformat()))
                continue
            if not args.date and on_record and day < on_record:
                refused.append("%s is stamped %s, which is ahead of today (%s); refusing to move it "
                               "backwards" % (page, on_record.isoformat(), day.isoformat()))
                continue
    if refused:
        print("FAIL")
        for line in refused:
            print("  " + line)
        return 2

    moved = []
    for page in pages:
        record = records.get(page) or {}
        if not os.path.exists(path_of(page)):
            print("FAIL: %s does not exist; nothing to stamp" % page, file=sys.stderr)
            return 2
        d = digest(path_of(page))
        if args.date:
            if record.get("sha256") == d and record.get("date") == day.isoformat():
                continue
        elif record.get("sha256") == d:
            continue
        records[page] = {"sha256": d, "date": day.isoformat()}
        moved.append((page, record.get("date") or "(none)", day.isoformat()))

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
