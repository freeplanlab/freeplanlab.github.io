#!/usr/bin/env python3
"""Write compare.html's grid from the catalogue, the same source the tools page reads.

The page used to be hand-written, so it froze at the 24 plans that existed when it was written while
the catalogue grew past eighty. Every card here comes from the record, through the same card builder
the tools page uses, so the limit line, the date and the mark are the same on both pages.

  python3 _build/compare_page.py          rewrite the grid, the count and the date range
"""
import html
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render  # noqa: E402

ROOT = render.ROOT
PATH = os.path.join(ROOT, "compare.html")
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]


def long_date(iso):
    y, m, d = (int(x) for x in iso.split("-"))
    return "%d %s %d" % (d, MONTHS[m - 1], y)


def verified_tools():
    out = []
    for sec in render.SECTIONS:
        for t in sec["tools"]:
            r = t["record"]
            if (r.get("free_plan") or {}).get("status") == "verified":
                out.append((t, sec))
    return out


def main():
    tools = verified_tools()
    dates = sorted((t["record"].get("free_plan") or {}).get("read_date") for t, _ in tools
                   if (t["record"].get("free_plan") or {}).get("read_date"))
    cards = []
    for t, sec in tools:
        card = render.card_html(t, sec, band=True).rstrip("\n")
        card = card.replace('<a class="card', '<a id="%s" class="card' % html.escape(t["slug"], quote=True), 1)
        cards.append(card)
    grid = '<section class="wrap">\n  <div class="grid">\n' + "\n".join(cards) + "\n  </div>\n</section>"

    text = open(PATH, encoding="utf-8").read()
    start = text.index('<section class="wrap">')
    end = text.index("</section>", start) + len("</section>")
    text = text[:start] + grid + text[end:]

    text = re.sub(r'<div class="kicker mono"><span class="pulse"></span>[^<]*</div>',
                  '<div class="kicker mono"><span class="pulse"></span>%d free plans, one card each</div>'
                  % len(tools), text, count=1)
    stamp = ("Rows checked between %s and %s, each on the day we read that tool&rsquo;s own page"
             % (long_date(dates[0]), long_date(dates[-1])))
    text = re.sub(r'<div class="stamp mono">.*?</div>',
                  '<div class="stamp mono">%s</div>' % stamp, text, count=1, flags=re.S)
    open(PATH, "w", encoding="utf-8").write(text)
    print("compare.html: %d cards, rows read %s to %s" % (len(tools), dates[0], dates[-1]))


if __name__ == "__main__":
    main()
