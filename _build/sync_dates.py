#!/usr/bin/env python3
"""Keep every checked date equal to the date on the tool's own page.

The rule on this site: a date is the day we read that tool's own page. Nothing
is bumped in bulk, and no date is copied from another row. This script reads
each tools/<slug>.html, takes the "checked <date>" line off the page itself,
and writes that date into:

  - the matching row of compare.html
  - the matching card of tools.html

Run it before every push:  python3 _build/sync_dates.py
"""
import datetime
import glob
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def parse(text):
    return datetime.datetime.strptime(text.strip(), "%d %B %Y")


def tool_dates():
    """slug -> the date printed on that tool's own page."""
    dates = {}
    for path in sorted(glob.glob(os.path.join(ROOT, "tools", "*.html"))):
        html = open(path, encoding="utf-8").read()
        found = re.search(r'class="chk">checked ([^<]+)<', html)
        if found:
            dates[os.path.basename(path)[:-5]] = found.group(1).strip()
    return dates


def sync_compare(dates):
    path = os.path.join(ROOT, "compare.html")
    html = open(path, encoding="utf-8").read()
    changed = []

    def fix_row(match):
        slug = match.group(1)
        date = dates.get(slug)
        if not date:
            return match.group(0)
        row = match.group(0)
        new = re.sub(
            r'(<td class="dt" data-l="Checked">)[^<]*(</td>)',
            lambda m: m.group(1) + date + m.group(2),
            row,
            count=1,
        )
        if new != row:
            changed.append(slug)
        return new

    html = re.sub(
        r'<td class="nm2"><a href="tools/([a-z0-9-]+)\.html">.*?'
        r'<td class="dt" data-l="Checked">[^<]*</td>',
        fix_row,
        html,
        flags=re.S,
    )

    slugs = re.findall(r'<td class="nm2"><a href="tools/([a-z0-9-]+)\.html">', html)
    used = sorted({dates[s] for s in slugs if s in dates}, key=parse)
    if used:
        if len(used) == 1:
            stamp = "All %d rows checked %s, each on that tool&rsquo;s own page" % (len(slugs), used[0])
        else:
            stamp = "Rows checked between %s and %s, each on the day we read that tool&rsquo;s own page" % (
                used[0],
                used[-1],
            )
        html = re.sub(
            r'<div class="stamp mono">[^<]*</div>',
            '<div class="stamp mono">%s</div>' % stamp,
            html,
            count=1,
        )

    open(path, "w", encoding="utf-8").write(html)
    return changed


def sync_tools(dates):
    path = os.path.join(ROOT, "tools.html")
    html = open(path, encoding="utf-8").read()
    changed = []

    def fix_card(match):
        slug = match.group(1)
        date = dates.get(slug)
        if not date:
            return match.group(0)
        card = match.group(0)
        new = re.sub(
            r'(<div class="go">Checked )[^<]*(</div>)',
            lambda m: m.group(1) + date + m.group(2),
            card,
            count=1,
        )
        if new != card:
            changed.append(slug)
        return new

    html = re.sub(
        r'<a class="card"[^>]*href="tools/([a-z0-9-]+)\.html">.*?</a>',
        fix_card,
        html,
        flags=re.S,
    )
    open(path, "w", encoding="utf-8").write(html)
    return changed


def sync_home_note(dates):
    """The home page's claim about when the tool pages were last re-checked."""
    path = os.path.join(ROOT, "index.html")
    html = open(path, encoding="utf-8").read()
    used = sorted(set(dates.values()), key=parse)
    if not used:
        return False
    if len(used) == 1:
        claim = "All %d tool pages were last re-checked on %s." % (len(dates), used[0])
    else:
        claim = "%d tool pages, last re-checked between %s and %s." % (len(dates), used[0], used[-1])
    new = re.sub(
        r'<p class="foldnote">[^<]*</p>',
        '<p class="foldnote">%s</p>' % claim,
        html,
        count=1,
    )
    if new != html:
        open(path, "w", encoding="utf-8").write(new)
        return True
    return False


def main():
    dates = tool_dates()
    if not dates:
        raise SystemExit("no tool pages found")
    cmp_changed = sync_compare(dates)
    tools_changed = sync_tools(dates)
    note_changed = sync_home_note(dates)
    print("tool pages read:", len(dates))
    print("compare rows re-dated:", len(cmp_changed), cmp_changed)
    print("tools cards re-dated:", len(tools_changed), tools_changed)
    print("home re-check note updated:", note_changed)


if __name__ == "__main__":
    main()
