#!/usr/bin/env python3
"""Write compare.html's grid from the catalogue, the same source the tools page reads.

The page used to be hand-written, so it froze at the 24 plans that existed when it was written while
the catalogue grew past eighty. Every card here comes from the record, through the same card builder
the tools page uses, so the limit line, the date and the mark are the same on both pages.

  python3 _build/compare_page.py          rewrite the grid, the count and the date range
"""
import html
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render  # noqa: E402

ROOT = render.ROOT
PATH = os.path.join(ROOT, "compare.html")
PAIRS_PATH = os.path.join(ROOT, "data", "comparisons.json")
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


def pair_card(pair, records):
    """A head-to-head card: both free plans on one card, each side linking to its own page."""
    a, b = records[pair["a"]], records[pair["b"]]
    marks = []
    for slug in (pair["a"], pair["b"]):
        f = (render.MARKS.get(slug) or {}).get("file", "")
        if f:
            marks.append('<img src="assets/%s" alt="" style="width:50%%;padding:12px">' % f)
    band = ('<div class="cband"><span class="plate" style="gap:2px">%s</span></div>' % "".join(marks)
            if marks else '<div class="cband"><span class="cname">%s vs %s</span></div>'
            % (html.escape(a["name"]), html.escape(b["name"])))
    dates = " and ".join(render.long_date((r.get("free_plan") or {}).get("read_date"))
                         for r in (a, b) if (r.get("free_plan") or {}).get("read_date"))
    rows = "".join(
        '<b><a href="tools/%s.html">%s</a></b> %s<br>' % (r["slug"], html.escape(r["name"]),
                                                          html.escape(render.free_line(r)))
        for r in (a, b))
    if rows.endswith("<br>"):
        rows = rows[:-4]
    return (
        '<div class="card" id="%s">\n'
        '  %s\n'
        '  <div class="u-line">Read %s</div>\n'
        '  <div class="nm">%s vs %s</div>\n'
        '  <div class="tl">%s</div>\n'
        '  <span class="u-pill">Head to head</span>\n'
        '  <span class="u-more">Both free plans, each on its own page <span aria-hidden="true">\u2192</span></span>\n'
        '</div>' % (html.escape(pair["a"], quote=True), band, html.escape(dates),
                    html.escape(a["name"]), html.escape(b["name"]), rows)
    )


def head_to_head(records):
    pairs = json.load(open(PAIRS_PATH, encoding="utf-8")).get("pairs") or []
    pairs = [p for p in pairs if p.get("a") in records and p.get("b") in records]
    if not pairs:
        return ""
    cards = "\n".join(pair_card(p, records) for p in pairs)
    return ('<section class="wrap" id="headtohead">\n'
            '  <div class="sec-h"><div class="sec-ttl"><h2>Head to head</h2>'
            '<span class="sec-lbl mono">Free plan against free plan</span></div></div>\n'
            '  <p class="sect-sub">The comparisons this channel has done the most work on. Both free plans on a '
            'card are the ones their own pages state, with the day each was read.</p>\n'
            '  <div class="grid">\n%s\n  </div>\n</section>' % cards)


def main():
    tools = verified_tools()
    dates = sorted((t["record"].get("free_plan") or {}).get("read_date") for t, _ in tools
                   if (t["record"].get("free_plan") or {}).get("read_date"))
    records = {t["record"]["slug"]: t["record"] for t, _ in tools}
    cards = []
    for t, sec in tools:
        card = render.card_html(t, sec, band=True).rstrip("\n")
        card = card.replace('<a class="card', '<a id="plan-%s" class="card' % html.escape(t["slug"], quote=True), 1)
        cards.append(card)
    grid = ('<section class="wrap" id="everyplan">\n  <div class="grid">\n' + "\n".join(cards)
            + "\n  </div>\n</section>")
    h2h = head_to_head(records)

    text = open(PATH, encoding="utf-8").read()
    # every content section of the page lives between the first <section class="wrap"> and </main>,
    # so that whole span is rewritten: head to head first, then the list of every free plan
    start = text.index('<section class="wrap"')
    end = text.index("</main>", start)
    text = text[:start] + (h2h + "\n" if h2h else "") + grid + "\n" + text[end:]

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
