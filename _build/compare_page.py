#!/usr/bin/env python3
"""Write compare.html: every comparison the site stands behind, one card each, grouped by section.

A card is two or three tools that do the same job, put against each other. The pairings live in
data/comparisons.json (the map), and everything a card says about a tool - its free line, the day
that line was read, its mark - comes from the tool's own record through the same builder the tools
page uses. Nothing here is one card per tool: the full list of every free plan stays on tools.html.

The "better for what" line is computed from the records' own fields, never written by hand: the
commercial-use position each record states, and whether a free-plan figure exists at all. Where the
records do not separate the tools, the card says they match on the record instead of inventing a
verdict.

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

SCHEDULED = {}
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]

TITLE = "Free plan against free plan: every comparison | FreePlan Lab"
DESC = ("Every comparison on the site: the tools that do the same job, put against each other, with "
        "each side's free plan, the day we read it, and which one is better for what on the record. "
        "Every free plan is also listed on the tools page.")


def scheduled_dates():
    """A scheduled video's date comes from data/upcoming.json, which follows Studio, so a card never
    promises an episode on a day the channel has moved it off."""
    try:
        items = json.load(open(os.path.join(ROOT, "data", "upcoming.json"), encoding="utf-8")).get("items") or []
    except (OSError, ValueError):
        return {}
    return {i["id"]: i["date"] for i in items if i.get("id") and i.get("date")}


def long_date(iso):
    y, m, d = (int(x) for x in iso.split("-"))
    return "%d %s %d" % (d, MONTHS[m - 1], y)


def records_by_slug():
    out = {}
    for sec in render.SECTIONS:
        for t in sec["tools"]:
            out[t["record"]["slug"]] = t["record"]
    return out


def free_status(rec):
    return (rec.get("free_plan") or {}).get("status") or "unverified"


def commercial(rec):
    return (rec.get("commercial_use") or {}).get("status") or "unverified"


def names_of(recs):
    return ", ".join(r["name"] for r in recs)


def _and(items):
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + " and " + items[-1]


def verdict(recs):
    """Which one is better for what, from the records' own fields. No claim beyond them."""
    verified = [r for r in recs if free_status(r) == "verified"]
    unverified = [r for r in recs if free_status(r) == "unverified"]
    nolisted = [r for r in recs if free_status(r) == "none_listed"]

    if not verified:
        if nolisted and unverified:
            return ("Nothing free to weigh: %s list no free plan, and %s publish no free-plan figure."
                    % (_and([r["name"] for r in nolisted]), _and([r["name"] for r in unverified])))
        if nolisted:
            return "Neither lists a free plan, so there is nothing free to compare here."
        return "Neither company publishes a free-plan figure, so there is nothing to weigh yet."

    if unverified or nolisted:
        gaps = []
        if unverified:
            gaps.append("%s publishes no free-plan figure" % _and([r["name"] for r in unverified]))
        if nolisted:
            gaps.append("%s lists no free plan" % _and([r["name"] for r in nolisted]))
        return ("Only %s %s a published free plan - %s - so the card compares the limits that can "
                "actually be read." % (_and([r["name"] for r in verified]),
                                       "has" if len(verified) == 1 else "have", "; ".join(gaps)))

    allowed = [r for r in verified if commercial(r) == "allowed"]
    barred = [r for r in verified if commercial(r) == "not_allowed"]

    if allowed and barred:
        return ("For anything you plan to sell: %s. %s commercial use of what you make; the terms of "
                "%s bar it without written permission."
                % (_and([r["name"] for r in allowed]),
                   "Its terms allow" if len(allowed) == 1 else "Their terms allow",
                   _and([r["name"] for r in barred])))
    if len(allowed) == len(verified):
        return ("All of them allow commercial use of what you make on free, so the difference is the "
                "limit on each line above.")
    if len(barred) == len(verified):
        return ("None of them lets you sell what you make on free: every terms page here bars commercial "
                "use without written permission.")
    if barred:
        return ("For anything you plan to sell: not %s, whose terms bar commercial use. The other pages "
                "here do not state a position either way." % _and([r["name"] for r in barred]))
    return ("They match on the record: none of these pages settles commercial use, so the limits above "
            "are the whole difference.")


def band(slugs, names):
    files = [(render.MARKS.get(s) or {}).get("file", "") for s in slugs]
    files = [f for f in files if f]
    if not files:
        return '<div class="cband"><span class="cname">%s</span></div>' % html.escape(" vs ".join(names))
    width = 100.0 / len(files)
    imgs = "".join('<img src="assets/%s" alt="" style="width:%s%%;padding:12px">'
                   % (html.escape(f, quote=True), ("%g" % width)) for f in files)
    return '<div class="cband"><span class="plate" style="gap:2px">%s</span></div>' % imgs


def card(entry, records):
    slugs = entry["tools"]
    recs = [records[s] for s in slugs]
    names = [r["name"] for r in recs]
    rows = []
    for r in recs:
        iso = (r.get("free_plan") or {}).get("read_date")
        read = ' <span class="mono">read %s</span>' % long_date(iso) if iso else ""
        rows.append('<b><a href="tools/%s.html">%s</a></b> %s%s<br>'
                    % (r["slug"], html.escape(r["name"]), html.escape(render.free_line(r)), read))
    limits = "".join(rows)
    if limits.endswith("<br>"):
        limits = limits[:-4]

    video = entry.get("video") or {}
    if video.get("live"):
        when = "Video &middot; %s" % long_date(video["date"])
        tail = ('<a class="u-more" href="https://www.youtube.com/watch?v=%s" target="_blank" rel="noopener">'
                'Watch the comparison <span aria-hidden="true">&rarr;</span></a>'
                % html.escape(video["id"], quote=True))
        pill = "Head to head &middot; video"
    elif video:
        when_iso = SCHEDULED.get(video.get("id")) or video["date"]
        when = "Video on %s" % long_date(when_iso)
        tail = '<span class="u-more">Video goes live on %s</span>' % long_date(when_iso)
        pill = "Head to head"
    else:
        when = "Read from the records"
        tail = '<span class="u-more">Both records read, no episode yet</span>'
        pill = "Head to head"

    return ('<div class="card ccard" id="%s">\n'
            '  <a class="ccover" href="compare/%s.html" aria-label="%s: both free plans side by side"></a>\n'
            '  %s\n'
            '  <div class="u-line">%s</div>\n'
            '  <div class="nm">%s</div>\n'
            '  <div class="tl">%s</div>\n'
            '  <div class="tl"><b>Better for what:</b> %s</div>\n'
            '  <span class="u-pill">%s</span>\n'
            '  %s\n'
            '</div>') % (html.escape(entry["slug"], quote=True),
                         html.escape("-vs-".join(slugs), quote=True),
                         html.escape(" vs ".join(names), quote=True),
                         band(slugs, names), when,
                         html.escape(" vs ".join(names)), limits, html.escape(verdict(recs)), pill, tail)


def section(anchor, title, label, sub, cards):
    return ('<section class="wrap" id="%s">\n'
            '  <div class="sec-h"><div class="sec-ttl"><h2>%s</h2>'
            '<span class="sec-lbl mono">%s</span></div></div>\n'
            '  <p class="sect-sub">%s</p>\n'
            '  <div class="grid">\n%s\n  </div>\n</section>'
            % (anchor, html.escape(title), label, sub, "\n".join(cards)))


def head_tags(text):
    text = re.sub(r"<title>.*?</title>", "<title>%s</title>" % TITLE, text, count=1, flags=re.S)
    for pat in ('<meta name="description" content="[^"]*">',
                '<meta property="og:description" content="[^"]*">',
                '<meta name="twitter:description" content="[^"]*">'):
        text = re.sub(pat, pat.split(' content=')[0] + ' content="%s">' % html.escape(DESC, quote=True),
                      text, count=1)
    for pat in ('<meta property="og:title" content="[^"]*">',
                '<meta name="twitter:title" content="[^"]*">'):
        text = re.sub(pat, pat.split(' content=')[0] + ' content="%s">' % html.escape(TITLE, quote=True),
                      text, count=1)
    return text


def main():
    global SCHEDULED
    SCHEDULED = scheduled_dates()
    data = json.load(open(DATA, encoding="utf-8"))
    records = records_by_slug()
    order = [s["id"] for s in render.SECTIONS]
    titles = {s["id"]: (s.get("title") or s.get("name") or s["id"]) for s in render.SECTIONS}

    entries = [c for c in data.get("comparisons") or []
               if all(t in records for t in c["tools"])]

    by_section = {}
    for entry in entries:
        by_section.setdefault(entry.get("section"), []).append(entry)

    sections = []
    for sec in sorted(by_section, key=lambda s: order.index(s) if s in order else 99):
        cards = [card(e, records) for e in by_section[sec]]
        sections.append(section(sec, titles.get(sec, sec.title()), "Free plan against free plan",
                                "The tools in this section that do the same job, each side&rsquo;s free "
                                "limit with the day it was read.", cards))

    with_video = [e for e in entries if (e.get("video") or {}).get("live")]
    tools_used = {t for e in entries for t in e["tools"]}
    kicker = ("%d comparisons between %d tools, %d of them with a video"
              % (len(entries), len(tools_used), len(with_video)))

    dates = sorted((records[t].get("free_plan") or {}).get("read_date")
                   for t in tools_used if (records[t].get("free_plan") or {}).get("read_date"))
    stamp = ("Every limit here was read on the tool&rsquo;s own page, between %s and %s"
             % (long_date(dates[0]), long_date(dates[-1])))

    hero = ('<div class="wrap hero" style="padding-top:46px">\n'
            '  <div class="kicker mono"><span class="pulse"></span>%s</div>\n'
            '  <h1>Side by side.</h1>\n'
            '  <p class="lede">Every tool on the site, put against the tool that does its job, and the '
            'free plan each one states beside the other with the day we read it. A card with a video '
            'opens the video. The full list of every free plan is on the <a href="tools.html">tools '
            'page</a>.</p>\n'
            '  <div class="stamp mono">%s</div>\n'
            '</div>' % (kicker, stamp))

    text = open(PATH, encoding="utf-8").read()
    start = text.index('<div class="wrap hero"')
    end = text.index("</main>", start)
    text = text[:start] + "\n".join([hero] + sections) + "\n" + text[end:]
    text = head_tags(text)
    open(PATH, "w", encoding="utf-8").write(text)
    print("compare.html: %d comparison cards over %d tools in %d sections, %d with a video, limits read %s to %s"
          % (len(entries), len(tools_used), len(sections), len(with_video), dates[0], dates[-1]))


if __name__ == "__main__":
    main()
