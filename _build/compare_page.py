#!/usr/bin/env python3
"""Write compare.html: one card per head-to-head this channel has made.

The page is not one card per tool. The comparisons themselves are the record of the Compared Tools
playlist on the channel, listed in data/comparisons.json with the catalogue slugs each video put
against each other. Every limit, date and mark on a card comes from the tool's own record, through
the same line builder the tools page uses, so the two pages can never disagree. The full list of
every free plan stays on tools.html.

  python3 _build/compare_page.py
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
DATA = os.path.join(ROOT, "data", "comparisons.json")

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]


def long_date(iso):
    y, m, d = (int(x) for x in iso.split("-"))
    return "%d %s %d" % (d, MONTHS[m - 1], y)


TITLE = "Free plan against free plan: the comparisons | FreePlan Lab"
DESC = ("The head-to-heads this channel has made: the free plan each tool states, side by side, with "
        "the day each was read and the video that goes with it. Every free plan on the site is on the tools page.")


def records_by_slug():
    out = {}
    for sec in render.SECTIONS:
        for t in sec["tools"]:
            out[t["record"]["slug"]] = t["record"]
    return out


def band(slugs, names):
    """The marks of the tools on the card, side by side on one plate. Never redrawn, only placed."""
    files = [(render.MARKS.get(s) or {}).get("file", "") for s in slugs]
    files = [f for f in files if f]
    if not files:
        return '<div class="cband"><span class="cname">%s</span></div>' % html.escape(" vs ".join(names))
    width = 100.0 / len(files)
    imgs = "".join('<img src="assets/%s" alt="" style="width:%s%%;padding:12px">'
                   % (html.escape(f, quote=True), ("%g" % width)) for f in files)
    return '<div class="cband"><span class="plate" style="gap:2px">%s</span></div>' % imgs


def card(entry, records, kind):
    slugs = [s for s in entry["tools"] if s in records]
    recs = [records[s] for s in slugs]
    names = [r["name"] for r in recs]
    rows = []
    for r in recs:
        iso = (r.get("free_plan") or {}).get("read_date")
        read = ' <span class="mono">read %s</span>' % long_date(iso) if iso else ""
        rows.append('<b><a href="tools/%s.html">%s</a></b> %s%s<br>'
                    % (r["slug"], html.escape(r["name"]), html.escape(render.free_line(r)), read))
    tl = "".join(rows)
    if tl.endswith("<br>"):
        tl = tl[:-4]

    video = entry.get("video") or {}
    if kind == "live" and video.get("id"):
        when = "Video &middot; %s" % long_date(video["date"])
        tail = ('<a class="u-more" href="https://www.youtube.com/watch?v=%s" target="_blank" rel="noopener">'
                'Watch the comparison <span aria-hidden="true">&rarr;</span></a>'
                % html.escape(video["id"], quote=True))
    elif kind == "to_come":
        when = "Video on %s" % long_date(video["date"])
        tail = ('<span class="u-more">Video goes live on %s</span>' % long_date(video["date"]))
    else:
        when = "No video for this one"
        tail = '<span class="u-more">Read from the two records</span>'

    return ('<div class="card" id="%s">\n'
            '  %s\n'
            '  <div class="u-line">%s</div>\n'
            '  <div class="nm">%s</div>\n'
            '  <div class="tl">%s</div>\n'
            '  <span class="u-pill">Head to head</span>\n'
            '  %s\n'
            '</div>') % (html.escape(entry["slug"], quote=True), band(slugs, names), when,
                         html.escape(" vs ".join(names)), tl, tail)


def section(anchor, title, label, sub, cards):
    return ('<section class="wrap" id="%s">\n'
            '  <div class="sec-h"><div class="sec-ttl"><h2>%s</h2>'
            '<span class="sec-lbl mono">%s</span></div></div>\n'
            '  <p class="sect-sub">%s</p>\n'
            '  <div class="grid">\n%s\n  </div>\n</section>'
            % (anchor, title, label, sub, "\n".join(cards)))


def main():
    data = json.load(open(DATA, encoding="utf-8"))
    records = records_by_slug()

    live = [c for c in data.get("comparisons") or [] if c.get("video", {}).get("id")]
    from_records = (data.get("no_video") or []) + (data.get("to_come") or [])
    live = [c for c in live if all(s in records for s in c["tools"])]
    from_records = [c for c in from_records if all(s in records for s in c["tools"])]

    live_cards = [card(c, records, "live") for c in live]
    rec_cards = [card(c, records, "no_video") for c in (data.get("no_video") or []) if all(s in records for s in c["tools"])]
    rec_cards += [card(c, records, "to_come") for c in (data.get("to_come") or []) if all(s in records for s in c["tools"])]

    total = len(live_cards) + len(rec_cards)
    kicker = "%d comparisons between tools, %d of them with a video" % (total, len(live_cards))

    used = sorted({s for c in live + from_records for s in c["tools"]})
    dates = sorted((records[s].get("free_plan") or {}).get("read_date") for s in used
                   if (records[s].get("free_plan") or {}).get("read_date"))
    stamp = ("Every limit here was read on the tool&rsquo;s own page, between %s and %s"
             % (long_date(dates[0]), long_date(dates[-1])))

    hero = ('<div class="wrap hero" style="padding-top:46px">\n'
            '  <div class="kicker mono"><span class="pulse"></span>%s</div>\n'
            '  <h1>Side by side.</h1>\n'
            '  <p class="lede">The tools this channel has put against each other, the free plan each one '
            'states beside the other, and the day we read it. Where the comparison is a video, the card '
            'opens it. The full list of every free plan is on the <a href="tools.html">tools page</a>.</p>\n'
            '  <div class="stamp mono">%s</div>\n'
            '</div>' % (kicker, stamp))

    parts = [hero]
    if live_cards:
        parts.append(section("withvideo", "Head to head, with the video", "Free plan against free plan",
                             "One card per comparison the channel has made, the tools named against each "
                             "other, each side&rsquo;s free limit and the day it was read.", live_cards))
    if rec_cards:
        parts.append(section("fromrecords", "Compared here, no episode yet", "Free plan against free plan",
                             "Pairs the site compares from the two records alone, or whose episode has not "
                             "gone live. The limits and the dates are the same ones the tool pages carry.",
                             rec_cards))

    text = open(PATH, encoding="utf-8").read()
    start = text.index('<div class="wrap hero"')
    end = text.index("</main>", start)
    text = text[:start] + "\n".join(parts) + "\n" + text[end:]

    text = head_tags(text)
    open(PATH, "w", encoding="utf-8").write(text)
    print("compare.html: %d comparison cards (%d with a video), limits read %s to %s"
          % (total, len(live_cards), dates[0], dates[-1]))


def head_tags(text):
    text = re.sub(r"<title>.*?</title>", "<title>%s</title>" % TITLE, text, count=1, flags=re.S)
    text = re.sub(r'<meta name="description" content="[^"]*">',
                  '<meta name="description" content="%s">' % html.escape(DESC, quote=True),
                  text, count=1)
    text = re.sub(r'<meta property="og:title" content="[^"]*">',
                  '<meta property="og:title" content="%s">' % html.escape(TITLE, quote=True), text, count=1)
    text = re.sub(r'<meta property="og:description" content="[^"]*">',
                  '<meta property="og:description" content="%s">' % html.escape(DESC, quote=True), text, count=1)
    text = re.sub(r'<meta name="twitter:title" content="[^"]*">',
                  '<meta name="twitter:title" content="%s">' % html.escape(TITLE, quote=True), text, count=1)
    text = re.sub(r'<meta name="twitter:description" content="[^"]*">',
                  '<meta name="twitter:description" content="%s">' % html.escape(DESC, quote=True), text, count=1)
    return text


if __name__ == "__main__":
    main()
