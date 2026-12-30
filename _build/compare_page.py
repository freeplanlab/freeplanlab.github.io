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


CADENCE = [
    ("daily", r"\b(each day|a day|per day|daily|every day|each 24 hours)\b"),
    ("every few hours", r"\bevery (?:[0-9]+|two|three|four|five|six) hours?\b"),
    ("weekly", r"\b(a week|per week|weekly|each week)\b"),
    ("one time", r"\b(one time|one-time|once|sign-up|signup|at sign-in)\b"),
    ("monthly", r"\b(a month|per month|monthly|each month)\b"),
]
# one tool in a sentence, and both in a sentence: the verb has to agree with the subject
CADENCE_NOUN = {"daily": "a daily refill", "every few hours": "a refill every few hours",
                "weekly": "a weekly refill", "monthly": "a monthly refill",
                "one time": "a one-time amount"}
CADENCE_TEXT = {"daily": ("refills every day", "refill every day"),
                "every few hours": ("refills every few hours", "refill every few hours"),
                "weekly": ("refills every week", "refill every week"),
                "monthly": ("refills every month", "refill every month"),
                "one time": ("is a one-time amount", "are one-time amounts")}


def said_of(rec):
    fp = rec.get("free_plan") or {}
    return [str(x) for x in [fp.get("card_line")] + list(fp.get("facts") or []) if str(x or "").strip()]


def cadence(rec):
    """How the free allowance comes back, read only where the record puts a number beside it.

    A sentence that mentions a month without an amount in front of it is talking about the paid
    route or about what the free card does not print, and neither is a reset. Empty when the
    record says nothing this can read.
    """
    stated = refresh_state(rec)
    if stated == "disputed":
        return ""  # the record's own pages disagree, so there is no single stated reset
    if stated in dict(CADENCE):
        return stated
    for name, pat in CADENCE:
        for said in said_of(rec):
            for m in re.finditer(pat, said, re.I):
                before = said[max(0, m.start() - 40):m.start()]
                if not re.search(r"\d", before + m.group(0)):
                    continue
                if re.search(r"\b(no|not|without|never)\s+$", said[max(0, m.start() - 12):m.start()], re.I):
                    continue  # "no monthly credits" is the absence of a reset, not one
                return name
    return ""


ALLOWANCE_NOUN = (r"(?<![A-Za-z0-9])\d[\d,.]*\s*[KkMm]?\s+(?:[A-Za-z][A-Za-z-]*\s+){0,3}"
                  r"(?:credits?|generations?|images?|videos?|songs?|words?|minutes?|tokens?|compute units?|"
                  r"projects?|characters?|prompts?|messages?|searches?|requests?|assets?|notebooks?|sources?)")


def has_figure(rec):
    """A number on the free plan itself: an amount next to what it buys, not any digit on the page.

    "A limit every 5 hours" is a shape, not an allowance, and a page that says so publishes no
    number. Reading every digit as a figure is what let a page claim a figure it never gave.
    """
    return any(re.search(ALLOWANCE_NOUN, said, re.I) for said in said_of(rec))


def plan_phrase(rec):
    """What a record has on the free side, for the sentence that names the gap."""
    fp = rec.get("free_plan") or {}
    if fp.get("label") and free_status(rec) == "none_listed":
        label = fp["label"]
        return "has " + label[:1].lower() + label[1:]
    return {"verified": "has a published free plan",
            "free_no_ai": "gives a free plan for the product but no free AI allowance",
            "none_listed": "lists no free plan",
            "closed": "has closed"}.get(free_status(rec), "has no verified free plan here yet")


def first_said(rec):
    facts = [str(f).strip() for f in ((rec.get("free_plan") or {}).get("facts") or []) if str(f).strip()]
    if facts:
        return facts[0].strip().rstrip(".")
    return (rec.get("summary") or "").strip().rstrip(".")


def section_title(section):
    for s in render.SECTIONS:
        if s["id"] == section:
            return s.get("title") or s["id"]
    return "Tools"


WORDS = {2: "Both", 3: "All three", 4: "All four"}


def all_word(n):
    return WORDS.get(n, "All %d" % n)


def has_free_plan(rec):
    """Whether the record carries a free plan at all. A tool without one cannot allow anything on free."""
    return free_status(rec) in ("verified", "free_no_ai")


def doc_of(rec):
    return ((rec.get("commercial_use") or {}).get("doc") or "").strip()


def terms_of(name):
    """The possessive that reads naturally: a name that ends in a bracket takes "the terms of"."""
    return ("The terms of %s" % name) if name.endswith(")") else ("%s's terms" % name)


def refresh_state(rec):
    return ((rec.get("free_plan") or {}).get("refresh") or "").strip().lower()


def bar_phrase(rec, singular=False):
    """What the record says the bar is, and only the exception its own source states.

    An earlier version added "without written permission" to every barred tool. Only some
    agreements say that: the rest say a commercial licence is not included, that use is personal
    only, or nothing of the kind. The phrase now comes from the record, so no exception is printed
    that the source does not carry.
    """
    note = ((rec.get("commercial_use") or {}).get("note") or "").lower()
    plural, one = "bar", "bars"
    if "written permission" in note:
        return "%s commercial use without written permission" % (one if singular else plural)
    if "written consent" in note:
        return "%s commercial use without written consent" % (one if singular else plural)
    if "written license" in note or "written licence" in note:
        return ("requires a written licence for commercial use" if singular
                else "require a written licence for commercial use")
    if has_free_plan(rec):
        return ("does not allow commercial use on the free plan" if singular
                else "do not allow commercial use on the free plan")
    return "%s commercial use" % (one if singular else plural)


def whose_bar(rec):
    """The clause after "not X"."""
    return "whose terms " + bar_phrase(rec)


def its_bar(rec):
    """The same bar, as a clause that can stand on its own after a semicolon."""
    return "%s %s" % (terms_of(rec["name"]), bar_phrase(rec))


def bar_sentence(rec):
    """The bar in one sentence, with the record's own document when it names one."""
    d = doc_of(rec)
    name = rec["name"]
    if d:
        head = ("The %s of %s" % (d, name)) if name.endswith(")") else ("%s's %s" % (name, d))
        sep = ", " if ("," in d or any(ch.isdigit() for ch in d)) else " "
        return "%s%s%s." % (head, sep, bar_phrase(rec, singular=True))
    return "%s %s." % (terms_of(name), bar_phrase(rec))


def unset_clause(recs):
    """The tools whose commercial position is not settled, and which of the two ways it is not."""
    stated = [r["name"] for r in recs if commercial(r) == "not_stated"]
    unchecked = [r["name"] for r in recs if commercial(r) == "unverified"]
    parts = []
    if stated:
        parts.append("%s %s no position either way"
                     % (_and(stated), "states" if len(stated) == 1 else "state"))
    if unchecked:
        parts.append("%s %s not been checked for commercial use"
                     % (_and(unchecked), "has" if len(unchecked) == 1 else "have"))
    return " and ".join(parts)


def commercial_sentence(recs):
    """What the terms pages say, in the reader's terms, scoped to the plan the tool actually has.

    A tool with no free plan cannot "allow selling what you make on free": its terms are about the
    paid product, so it is reported that way. A tool whose agreement carries its own date is quoted
    with that date, so a 2024 document is not read as today's position.
    """
    allowed = [r for r in recs if commercial(r) == "allowed"]
    barred = [r for r in recs if commercial(r) == "not_allowed"]
    unset = [r for r in recs if commercial(r) in ("not_stated", "unverified")]
    free_ok = [r for r in allowed if has_free_plan(r)]
    free_no = [r for r in barred if has_free_plan(r)]
    paid_ok = [r for r in allowed if not has_free_plan(r)]
    paid_no = [r for r in barred if not has_free_plan(r)]

    if free_no and not free_ok and not unset and not paid_ok and not paid_no:
        return ("None of them lets you sell what you make on free: every free plan here is "
                "non-commercial.")
    if free_ok and not free_no and not unset and not paid_ok and not paid_no:
        return ("All of them allow commercial use of what you make on free, so the difference is "
                "the limit on each line above.")

    bits = []
    if free_ok and free_no:
        bits.append("For anything you plan to sell: %s. %s commercial use of what you make; %s."
                    % (_and([r["name"] for r in free_ok]),
                       "Its terms allow" if len(free_ok) == 1 else "Their terms allow",
                       "; ".join(its_bar(r) for r in free_no)))
    elif free_no:
        bits.append("For anything you plan to sell: not %s, %s."
                    % (_and([r["name"] for r in free_no]), whose_bar(free_no[0])))
    elif free_ok:
        bits.append("For anything you plan to sell: %s. %s commercial use of what you make on free."
                    % (_and([r["name"] for r in free_ok]),
                       "Its terms allow" if len(free_ok) == 1 else "Their terms allow"))
    for r in paid_ok:
        bits.append("%s allow commercial use." % terms_of(r["name"]))
    for r in paid_no:
        bits.append(bar_sentence(r))
    if (free_ok or free_no) and unset:
        clause = unset_clause(recs)
        bits.append(clause[:1].upper() + clause[1:] + ".")
    return " ".join(bits)


def allowance_sentence(plans):
    """What separates the allowances themselves, from the numbers and the reset in the records.

    Only what the records carry: whether each side publishes a number, and how each allowance comes
    back. When a record says neither, the sentence says that instead of implying a difference.
    """
    if len(plans) < 2:
        return ""
    bits = []
    figs = [has_figure(r) for r in plans]
    cads = [cadence(r) for r in plans]
    mixed_figs = any(figs) and not all(figs)
    if mixed_figs:
        with_f = [r["name"] for r, f in zip(plans, figs) if f]
        without = [r["name"] for r, f in zip(plans, figs) if not f]
        bits.append("%s %s a number for the free plan; %s %s none."
                    % (_and(with_f), "publishes" if len(with_f) == 1 else "publish",
                       _and(without), "publishes" if len(without) == 1 else "publish"))
    if all(cads) and len(set(cads)) > 1:
        groups = []
        for c in dict.fromkeys(cads):
            names = [r["name"] for r, cc in zip(plans, cads) if cc == c]
            groups.append("%s on %s" % (CADENCE_NOUN[c], _and(names)))
        bits.append("The allowance is shaped differently: %s."
                    % (", ".join(groups[:-1]) + " and " + groups[-1] if len(groups) > 1 else groups[0]))
    elif all(cads):
        bits.append("%s allowances %s." % (all_word(len(plans)), CADENCE_TEXT[cads[0]][1]))
    elif any(cads):
        with_c = [r["name"] for r, c in zip(plans, cads) if c]
        gaps = [r for r, c in zip(plans, cads) if not c]
        plain = [r["name"] for r in gaps if refresh_state(r) != "disputed"]
        disput = [r["name"] for r in gaps if refresh_state(r) == "disputed"]
        if plain:
            bits.append("Only %s %s how the allowance resets; %s %s not."
                        % (_and(with_c), "says" if len(with_c) == 1 else "say",
                           _and(plain), "does" if len(plain) == 1 else "do"))
        if disput:
            bits.append("%s disagree on whether the allowance renews."
                        % " and ".join(("%s's own pages" % n) if not n.endswith(")") else ("the pages of %s" % n)
                                     for n in disput))
    elif not mixed_figs:
        if all(figs):
            bits.append("Both pages publish a number for the free plan; neither says how it resets."
                        if len(plans) == 2 else
                        "All of them publish a number for the free plan; none says how it resets.")
        else:
            bits.append("Neither page publishes a number for the free plan or says how it resets."
                        if len(plans) == 2 else
                        "None of them publishes a number for the free plan or says how it resets.")
    return " ".join(bits)


def verdict(recs, section=None):
    """Which one is better for what, from the records' own fields and nothing else.

    The commercial position comes first when a page states one, because it decides whether the free
    plan is usable for work at all. When it does not, the allowance decides: the figure, then the
    reset. Where the records describe both plans the same way, the card says that plainly instead of
    inventing a winner or repeating the cards above it.
    """
    verified = [r for r in recs if free_status(r) == "verified" and (r["free_plan"].get("facts"))]
    noai = [r for r in recs if free_status(r) == "free_no_ai"]
    nolisted = [r for r in recs if free_status(r) == "none_listed"]
    unverified = [r for r in recs if free_status(r) == "unverified"]
    plans = verified + noai

    # Nothing on either side carries a published free plan.
    if not plans:
        bits = []
        if nolisted:
            bits.append("Neither is free on the vendor's own page. %s"
                        % " ".join("%s: %s." % (r["name"], first_said(r)) for r in nolisted))
        if unverified:
            bits.append("%s %s no verified free plan here yet, so there is no allowance to weigh."
                        % (_and([r["name"] for r in unverified]),
                           "has" if len(unverified) == 1 else "have"))
            cu = commercial_sentence(recs)
            if cu:
                bits.append(cu)
        title = section_title(section)
        bits.append("The free plans this site has read in this section are on the %s page." % title)
        return " ".join(bits)

    # One side has a plan and the other does not.
    if len(plans) < len(recs):
        gaps = [r for r in recs if r not in plans]
        head = ("Only %s %s a published free plan. "
                % (_and([r["name"] for r in plans]), "has" if len(plans) == 1 else "have"))
        rest = "; ".join("%s %s" % (r["name"], plan_phrase(r)) for r in gaps)
        cu = commercial_sentence(recs)
        return head + rest + ", so the card weighs only the limits that can be read." + (
            (" " + cu) if cu else "")

    # Both sides carry a plan: the terms, then the allowance, then the plain statement.
    bits = []
    cu = commercial_sentence(recs)
    if cu:
        bits.append(cu)
    allow = allowance_sentence(plans)
    if allow:
        bits.append(allow)
    if not cu:
        unchecked = [r for r in recs if commercial(r) == "unverified"]
        if unchecked:
            # nothing is reported about a tool nobody checked: the sentence says that instead of
            # giving it a position it never took
            clause = unset_clause(recs)
            bits.append(clause[:1].upper() + clause[1:] + ".")
        elif (len(bits) == 1 and bits[0].startswith("Neither page publishes a number")
                and len(plans) == 2):
            bits[0] = ("Neither page publishes a number for the free plan, says how it resets, or "
                       "states a commercial position.")
        else:
            bits.append("Neither page states a commercial position for the free plan.")
    return " ".join(bits)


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
                         html.escape(" vs ".join(names)), limits, html.escape(verdict(recs, entry.get("section"))), pill, tail)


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
    # the card bands carry their marks; give every one its box before it lands, so the grid does
    # not jump as the images arrive
    text = render.lazy_after_first(render.add_img_dims(text), eager=6)
    open(PATH, "w", encoding="utf-8").write(text)
    print("compare.html: %d comparison cards over %d tools in %d sections, %d with a video, limits read %s to %s"
          % (len(entries), len(tools_used), len(sections), len(with_video), dates[0], dates[-1]))


if __name__ == "__main__":
    main()
