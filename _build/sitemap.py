#!/usr/bin/env python3
"""Write sitemap.xml for the whole site.

lastmod is the day the page's own subject was last read, not the day the build last touched the
file. Every tool page prints that day against its source line ("Read on the vendor's own page:
<url>, 22 December 2026"), a section page inherits the newest read date among the tools it lists,
a comparison page the newest of the two it compares, and the home page the end of the range it
states under the folder grid. Only a page that prints no date at all falls back to the date of the
last commit that changed the file.

This matters more here than on another site: a rebuild rewrites every page, so a commit-date
sitemap told Google that all 146 URLs changed on the same afternoon while the pages themselves
said "read on 19 December". The dates a reader can check are the dates this file should carry.

Run: python3 _build/sitemap.py
"""
import datetime
import glob
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BASE = "https://freeplanlab.github.io/"

sys.path.insert(0, HERE)
import stamp_lastmod  # noqa: E402  the content stamps for the hand-written pages

TOP = [
    ("index.html", ""),
    ("tools.html", "tools.html"),
    ("videos.html", "videos.html"),
    ("compare.html", "compare.html"),
    ("trends.html", "trends.html"),
    ("ask.html", "ask.html"),
    ("whats-new.html", "whats-new.html"),
    ("licence.html", "licence.html"),
    ("resets.html", "resets.html"),
    ("export.html", "export.html"),
    ("how-we-check.html", "how-we-check.html"),
]


VENDOR = re.compile(r"Read on the vendor.{0,12}s own page:.*?(\d{1,2} [A-Z][a-z]+ \d{4})", re.S)
READ_ON = re.compile(r"read on (\d{1,2} [A-Z][a-z]+ \d{4})")
CHECKED = re.compile(r'class="chk">checked (\d{1,2} [A-Za-z]+ \d{4})')
LAST_CHECKED = re.compile(r"last checked (\d{1,2} [A-Za-z]+ \d{4})")


def parse(text):
    return datetime.datetime.strptime(text.strip(), "%d %B %Y").date()


def printed_dates(html):
    """The dates the page itself prints, newest last. Each pattern is tried in turn: the source line
    a tool page carries, then the plainer phrasings, so a page is dated by what it says about
    itself and never by the day its file was rewritten."""
    for pattern in (VENDOR, READ_ON, CHECKED, LAST_CHECKED):
        found = [parse(d) for d in pattern.findall(html)]
        if found:
            return found
    return []


def page_date(path):
    """The page's own newest printed date, or None when it prints none."""
    with open(path, encoding="utf-8") as f:
        found = printed_dates(f.read())
    return max(found) if found else None


def section_dates():
    """Section page -> the newest read date among the tools it lists.

    A section page prints no date of its own: its subject is the limits its cards carry, so the
    newest of those is the day that page's content was last true."""
    import catalogue
    out = {}
    for sec in catalogue.SECTIONS:
        days = []
        for t in sec["tools"]:
            record = t.get("record")
            if record:
                iso = (record.get("free_plan") or {}).get("read_date")
                if iso:
                    days.append(datetime.date.fromisoformat(iso))
        out[sec["file"]] = max(days) if days else None
    return out


def iso(date):
    return date.isoformat()


def git_date(path):
    out = subprocess.run(
        ["git", "log", "-1", "--format=%cs", "--", path],
        cwd=ROOT,
        capture_output=True,
        text=True,
    ).stdout.strip()
    return out or None


def tool_dates():
    """tools/<file>.html -> the day that page's own subject was read, or None.

    Tool pages print the day against their source line; section pages print no date of their own, so
    they take the newest read date among the tools they list."""
    sections = section_dates()
    dates = {}
    for path in sorted(glob.glob(os.path.join(ROOT, "tools", "*.html"))):
        # a file the site does not serve is not a page: underscore files are scratch, never published
        name = os.path.basename(path)
        if name.startswith(("_", ".")):
            continue
        dates[name] = page_date(path) or sections.get(name[:-5])
    return dates


def index_date(path):
    """The home page states a range under the folder grid ("between 19 December 2026 and
    30 December 2026"): the end of that range is the last day anything on it was checked."""
    with open(path, encoding="utf-8") as f:
        html = f.read()
    found = re.search(r'<p class="foldnote">([^<]*)</p>', html)
    if not found:
        return None
    stated = [parse(d) for d in re.findall(r"(\d{1,2} [A-Z][a-z]+ \d{4})", found.group(1))]
    return max(stated) if stated else None


def derived_date(filename):
    """The date a page earns from its own subject rather than from a stamp: the end of the home
    page's stated range, or the newest read date among the tools a section page lists. None when
    that source yields nothing, which is what the stamp check reports rather than letting the page
    fall back to its last commit."""
    if filename == "index.html":
        return index_date(os.path.join(ROOT, filename))
    if filename in ("tools.html", "compare.html"):
        stamped = [d for d in tool_dates().values() if d]
        return max(stamped) if stamped else None
    return None


def hand_written_date(filename):
    """(date, note) for a stamped page: the day its content last changed, and a warning when that
    stamp cannot be trusted. date is None when the page carries no stamp at all."""
    try:
        date = stamp_lastmod.recorded_date(filename)
        problem = stamp_lastmod.drift(filename)
    except stamp_lastmod.StampError as exc:
        # the stamp check cannot run at all; say why and fall back rather than failing the build
        return None, "sitemap: " + str(exc) + "; dating it from its last commit as a fallback"
    if not problem:
        return date, None
    if date is None:
        return None, "sitemap: " + problem + "; dating it from its last commit as a fallback"
    return date, "sitemap: " + problem + "; keeping the recorded date " + date.isoformat()


def top_date(filename, newest_tool):
    """(date, note) for one of the pages the sitemap lists at the top level."""
    if filename == "index.html":
        return derived_date(filename), None
    if filename in ("tools.html", "compare.html"):
        return newest_tool, None
    date = page_date(os.path.join(ROOT, filename))
    if date is not None:
        return date, None
    if filename in stamp_lastmod.PAGES:
        return hand_written_date(filename)
    return None, None


def main():
    tools = tool_dates()
    stamped = [d for d in tools.values() if d]
    newest_tool = max(stamped) if stamped else None

    entries = []
    for filename, url in TOP:
        # a hand-written page prints no date of its own: it takes the day its content last changed,
        # from its stamp, never the day a commit happened to touch the file
        date, note = top_date(filename, newest_tool)
        if note:
            print(note, file=sys.stderr)
        if date is None:
            raw = git_date(filename)
            date = datetime.date.fromisoformat(raw) if raw else None
        entries.append((BASE + url, date))

    for path in sorted(glob.glob(os.path.join(ROOT, "compare", "*.html"))):
        name = os.path.basename(path)
        date = page_date(path)
        if date is None:
            raw = git_date(os.path.join("compare", name))
            date = datetime.date.fromisoformat(raw) if raw else None
        entries.append((BASE + "compare/" + name, date))

    for name, date in sorted(tools.items()):
        if date is None:
            raw = git_date(os.path.join("tools", name))
            date = datetime.date.fromisoformat(raw) if raw else None
        entries.append((BASE + "tools/" + name, date))

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for loc, date in entries:
        if date:
            lines.append("  <url><loc>%s</loc><lastmod>%s</lastmod></url>" % (loc, iso(date)))
        else:
            lines.append("  <url><loc>%s</loc></url>" % loc)
    lines.append("</urlset>")
    out = os.path.join(ROOT, "sitemap.xml")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("pages in sitemap:", len(entries))
    for loc, date in entries[:9]:
        print(" ", loc, date)


if __name__ == "__main__":
    main()
