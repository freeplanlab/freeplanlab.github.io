#!/usr/bin/env python3
"""Write sitemap.xml for the whole site.

lastmod is the page's own checked date when the page prints one (every tool
page prints "checked <date>", tools.html and compare.html take theirs from the
tool pages, the home page states it under the folder grid). Pages that print no
checked date fall back to the date of the last commit that changed the file,
which is the only honest date the page itself carries.

Run: python3 _build/sitemap.py
"""
import datetime
import glob
import os
import re
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BASE = "https://freeplanlab.github.io/"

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


def parse(text):
    return datetime.datetime.strptime(text.strip(), "%d %B %Y").date()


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
    dates = {}
    for path in sorted(glob.glob(os.path.join(ROOT, "tools", "*.html"))):
        # a file the site does not serve is not a page: underscore files are scratch, never published
        if os.path.basename(path).startswith(("_", ".")):
            continue
        html = open(path, encoding="utf-8").read()
        found = re.search(r'class="chk">checked ([^<]+)<', html)
        if not found:
            # tool pages print the day their free plan was read, not a "checked" line
            found = re.search(r'read on (\d{1,2} [A-Za-z]+ \d{4})', html)
        dates[os.path.basename(path)] = parse(found.group(1)) if found else None
    return dates


def main():
    tools = tool_dates()
    stamped = [d for d in tools.values() if d]
    newest_tool = max(stamped) if stamped else None

    entries = []
    for filename, url in TOP:
        path = os.path.join(ROOT, filename)
        date = None
        if filename == "index.html":
            html = open(path, encoding="utf-8").read()
            found = re.search(r'<p class="foldnote">[^<]*?(\d{1,2} \w+ \d{4})', html)
            if found:
                date = parse(found.group(1))
        elif filename in ("tools.html", "compare.html"):
            date = newest_tool
        elif filename in ("licence.html", "resets.html", "export.html"):
            html = open(path, encoding="utf-8").read()
            found = re.search(r'class="chk">checked ([^<]+)<', html)
            if found:
                date = parse(found.group(1))
        if date is None:
            raw = git_date(filename)
            date = datetime.date.fromisoformat(raw) if raw else None
        entries.append((BASE + url, date))

    for path in sorted(glob.glob(os.path.join(ROOT, "compare", "*.html"))):
        name = os.path.basename(path)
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
    open(out, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("pages in sitemap:", len(entries))
    for loc, date in entries[:9]:
        print(" ", loc, date)


if __name__ == "__main__":
    main()
