#!/usr/bin/env python3
"""Render the site from the tools catalogue.

What it writes, all from _build/catalogue.py (which reads data/catalogue.json):
    tools.html            the section blocks and the filter chips
    tools/<section>.html  one page per section that has tools in it
    tools/<slug>.html     a page for every catalogue tool that has none yet
    index.html            the tool count on the folder row

It never touches a page the site already has by hand, and it never edits
trends.html or the trends row on the home page.

Rules from the catalogue it keeps:
  - a tool whose free_plan.status is not "verified" gets no free-plan claim and
    no free-plan facts anywhere on the site;
  - every free-plan fact shown carries its source URL and read date;
  - facts are credits and limits, never prices;
  - a section with no tools is not rendered at all.

Run: python3 _build/render.py
"""
import html
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from catalogue import SECTIONS, KINDORDER, KINDFILE, KINDLABEL, long_date, read, CLOSED, CLOSED_SLUGS  # noqa: E402
from tools_index import fix_counts  # noqa: E402

TOOLS = os.path.join(ROOT, "tools.html")
INDEX = os.path.join(ROOT, "index.html")
TOOLDIR = os.path.join(ROOT, "tools")

MARK_SECTION = "<!--section:%s-->"
MARK_GENERATED = "<!--generated:%s-->"


# ---------------------------------------------------------------- page chrome

def no_ldjson(text):
    """The page without its JSON-LD blocks: what the reader gets, for comparing one page to another."""
    return re.sub(r"<!--ldjson:start-->.*?<!--ldjson:end-->\n?", "", text, flags=re.S)


def no_design_js(text):
    """The page without the scripts the build adds after writing it.

    The design-system script lands on every page at the end of the run, so a page on disk carries
    it and the page this run just produced does not. Comparing the two lengths with it left in made
    every tool page look like somebody's longer hand-written work, and the build stopped
    regenerating it. Only the build's own scripts come out: the analytics and the carousel stay."""
    def drop(m):
        block = m.group(0)
        return "" if ("IntersectionObserver" in block or ".fresh[data-checked]" in block
                      or ".tnew[data-added]" in block) else block
    return re.sub(r"<script>.*?</script>\n?", drop, text, flags=re.S)


def head(src, slug, name, desc, brand=True):
    h = src[: src.index("</head>") + len("</head>")]
    # tools.html carries the directory's ItemList. A page built from its head is not the directory:
    # the list belongs to the page that shows it, so it is dropped here and each page adds its own
    # (section_page for a section, nothing for a tool page, which has BreadcrumbList only).
    h = no_ldjson(h)
    # one newline before </head>, so a page that appends its own JSON-LD does not open with a run of blanks
    h = h[: -len("</head>")].rstrip("\n") + "\n</head>"
    h = h.replace('<link rel="canonical" href="https://freeplanlab.github.io/tools.html">',
                  '<link rel="canonical" href="https://freeplanlab.github.io/tools/%s.html">' % slug)
    full = name + " | FreePlan Lab" if brand else name
    h = re.sub(r"<title>.*?</title>", "<title>%s</title>" % html.escape(full), h, count=1, flags=re.S)
    h = re.sub(r'(<meta name="description" content=")[^"]*(")',
               lambda m: m.group(1) + html.escape(desc, quote=True) + m.group(2), h, count=1)
    h = re.sub(r'(<meta property="og:title" content=")[^"]*(")',
               lambda m: m.group(1) + html.escape(full, quote=True) + m.group(2), h, count=1)
    h = re.sub(r'(<meta property="og:description" content=")[^"]*(")',
               lambda m: m.group(1) + html.escape(desc, quote=True) + m.group(2), h, count=1)
    h = re.sub(r'(<meta name="twitter:title" content=")[^"]*(")',
               lambda m: m.group(1) + html.escape(full, quote=True) + m.group(2), h, count=1)
    h = re.sub(r'(<meta name="twitter:description" content=")[^"]*(")',
               lambda m: m.group(1) + html.escape(desc, quote=True) + m.group(2), h, count=1)
    h = h.replace("https://freeplanlab.github.io/tools.html", "https://freeplanlab.github.io/tools/%s.html" % slug)
    h = h.replace('href="assets/', 'href="../assets/').replace('src="assets/', 'src="../assets/')
    return h


def chrome(src, marker, end):
    i = src.index(marker)
    j = src.index(end, i) + len(end)
    return (src[i:j].replace('href="assets/', 'href="../assets/').replace('src="assets/', 'src="../assets/')
            .replace('href="index.html#how"', 'href="../index.html#how"')
            .replace('href="how-we-check.html"', 'href="../how-we-check.html"')
            .replace('href="index.html"', 'href="../index.html"')
            .replace('href="tools.html"', 'href="../tools.html"')
            .replace('href="videos.html"', 'href="../videos.html"')
            .replace('href="compare.html"', 'href="../compare.html"')
            .replace('href="trends.html"', 'href="../trends.html"')
            .replace('href="ask.html"', 'href="../ask.html"')
            .replace('href="whats-new.html"', 'href="../whats-new.html"')
            .replace('action="tools.html"', 'action="../tools.html"'))


# ---------------------------------------------------------------------- cards

def short(text, limit=64):
    text = text.strip().rstrip(".")
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0]
    return cut + "\u2026"


def _without_free_prefix(text):
    """A record whose own sentence opens with "Free:" must not print the prefix twice.

    The line is built as "Free: " + the vendor's sentence, and two records in the catalogue
    write that sentence starting with the word itself, so the card read "Free: Free: try 50
    slides...". Strip the leading word from the sentence, never from the line.
    """
    stripped = re.sub(r"^\s*free\s*:\s*", "", text or "", flags=re.I)
    return stripped if stripped.strip() else (text or "")


def free_line(record):
    """The amber line on a card. No free-plan claim unless the catalogue verified one."""
    fp = record["free_plan"]
    if fp["status"] == "free_no_ai":
        said = (fp.get("card_line") or "").strip().rstrip(".")
        if not said and fp.get("facts"):
            said = str(fp["facts"][0]).strip().rstrip(".")
        return "Free: " + _without_free_prefix(said) if said else "Free plan, no free AI"
    if fp["status"] == "none_listed":
        # the card's own line carries the fact; the label above it already names the situation,
        # so repeating the label here printed the same sentence twice on one card
        said = (fp.get("card_line") or "").strip().rstrip(".")
        if said:
            return said[:1].upper() + said[1:]
        return fp.get("label") or "No free plan listed"
    if fp["status"] != "verified" or not fp["facts"]:
        return "Free plan: not verified"
    short = (fp.get("card_line") or "").strip()
    if short:
        return "Free: " + _without_free_prefix(short)
    facts = [f.strip() for f in fp["facts"]]
    lead = next((f for f in facts if re.match(r"^\d", f)), None)
    if lead is None:
        lead = next((f for f in facts if re.search(r"credit|minute|month|day|week|generation|video|image|word|prompt|resolution|export", f, re.I)), facts[0])
    lead = re.sub(r"^(The |A )?(free plan|free tier|page|FAQ|pricing page)\s+(lists?|says|shows|states)\s+", "", lead, flags=re.I)
    lead = re.sub(r"^lists?\s+", "", lead, flags=re.I).strip()
    # The vendor's own sentence, whole. A card never slices it mid-sentence: the phone shows
    # all of it and the desktop clamps it to whole lines (see a.card .lim in style.css).
    if lead and lead[-1] not in ".!?":
        lead += "."
    if len(lead) > 240:
        lead = lead[:240].rsplit(" ", 1)[0] + "\u2026"
    return "Free: " + _without_free_prefix(lead)


def free_plan_desc(r, date):
    """The snippet for a tool whose free plan is not a plain verified one.

    The label is the record's own words for the situation; where the record also carries a line
    about it, that line goes in the sentence while the sentence still fits a search result."""
    fp = r["free_plan"]
    if fp["status"] == "none_listed" and not fp.get("label"):
        # a plain no-free-plan tool keeps the sentence it already had
        return "Is %s free? No: %s's own page lists no free plan, read on %s." % (r["name"], r["vendor"], date)
    label = fp.get("label") or ("Free plan, no free AI" if fp["status"] == "free_no_ai" else "No free plan")
    base = "Is %s free? %s. Read on %s's own page, %s." % (r["name"], label, r["vendor"], date)
    said = (fp.get("card_line") or "").strip().rstrip(".")
    if said:
        longer = "Is %s free? %s: %s. Read on %s's own page, %s." % (r["name"], label, said, r["vendor"], date)
        if len(longer) <= 155:
            return longer
    return base


def card_warn(r):
    """The vendor's own warning that decides whether the free plan is usable at all."""
    for wr in (r.get("output_restrictions") or []):
        if wr.get("text"):
            return "Vendor warning: " + wr["text"].strip()
    return ""


def read_day(r):
    """The day we read the company's own page, as the card's top line."""
    d = (r.get("free_plan") or {}).get("read_date") or ""
    try:
        y, m, dd = d.split("-")
    except ValueError:
        return "date on the page"
    months = ["January", "February", "March", "April", "May", "June", "July",
              "August", "September", "October", "November", "December"]
    return "%d %s %s" % (int(dd), months[int(m) - 1], y)


def long_date(iso):
    """A date the way the pages print it: 30 December 2026."""
    months = ["January", "February", "March", "April", "May", "June", "July",
              "August", "September", "October", "November", "December"]
    try:
        y, m, dd = str(iso).split("-")
        return "%d %s %s" % (int(dd), months[int(m) - 1], y)
    except (ValueError, IndexError):
        return str(iso)


def status_label(record):
    """One label on every card, so the five situations a visitor meets read the same everywhere.

    It states only what the record states: verified with a figure, verified with the vendor
    publishing no number, a free plan for the product with no free AI allowance, no free plan
    listed, or not verified yet. Nothing is inferred. A record may carry its own `label` when the
    vendor's page needs more precise words than the five, and the label then replaces the words
    while the filter key and the colour stay the same.
    """
    fp = record["free_plan"]
    if fp.get("label"):
        # a record whose vendor needs more precise words than the default also gets its own filter
        # bucket when the default words would file it under a claim it does not support: Ideogram
        # gives new accounts no free plan, but older accounts keep a weekly allowance, so it is not
        # one of the tools that have no free plan at all. The badge keeps the paid styling.
        key = ("nofreeai" if fp["status"] == "free_no_ai" else
               "paidnew" if fp["status"] == "none_listed" else
               "unv" if fp["status"] != "verified" else "free")
        badge = {"nofreeai": "nopub", "paidnew": "paid"}.get(key, key)
        return (fp["label"], key, badge)
    if fp["status"] == "free_no_ai":
        return ("Free plan, no free AI", "nofreeai", "nopub")
    if fp["status"] == "none_listed":
        return ("No free plan", "paid", "paid")
    if fp["status"] != "verified" or not fp.get("facts"):
        return ("Not verified", "unv", "unv")
    said = " ".join([fp.get("card_line") or ""] + list(fp["facts"]))
    if re.search(r"no (fixed|published) (message|prompt|number|count)|publishes no|not published|does not publish",
                 said, re.I):
        return ("Verified free, no published limit", "nopub", "nopub")
    return ("Verified free", "free", "free")


def freshness(iso):
    """How old the read is, in words, and the date it is worked out from.

    The site is static and is not rebuilt on a schedule, so words baked at build time would go on
    saying "recently checked" for as long as nobody pushed. The span carries the day the page was
    read; the script in the page footer rewrites the words against the reader's own date, using the
    same thresholds how-we-check.html prints. The build-time words stay as the fallback for a
    browser that runs no script.
    """
    import datetime as _dt
    try:
        d = _dt.date.fromisoformat(iso)
    except (TypeError, ValueError):
        return ""
    days = (_dt.date.today() - d).days
    if days <= 14:
        words = "Recently checked"
    elif days <= 30:
        words = "Due for review"
    else:
        words = "May be outdated"
    return '<span class="fresh" data-checked="%s">%s</span>' % (iso, words)


def _data(name, default):
    path = os.path.join(ROOT, "data", name)
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


# The "what stops you first" line: the tool's own limit sentence, copied from its record.
STOPS = _data("stops_first.json", {})
# The pairing map: which tool this site puts each tool against, for the alternatives box.
_ALTS = _data("comparisons.json", {}).get("comparisons", [])


def stops_line(record):
    """The record's own limit sentence, or nothing. Never a generalisation about the tool."""
    line = (STOPS.get(record["slug"]) or "").strip()
    if not line:
        return ""
    facts = [f.strip() for f in (record["free_plan"].get("facts") or [])]
    if line not in facts:
        print("stops line skipped for %s: the record no longer carries that sentence" % record["slug"])
        return ""
    return line


def comparison_pages(slug):
    """The comparison pages this tool is on, from data/comparisons.json, in map order."""
    return [c for c in _ALTS if slug in (c.get("tools") or [])]


def alternatives(record):
    """The tool this site pairs it with, and a link straight to that comparison's own page."""
    slug = record["slug"]
    names = {}
    for sec in SECTIONS:
        for t in sec["tools"]:
            if t["record"]:
                names[t["slug"]] = t["record"]["name"]
    entries = comparison_pages(slug)
    if not entries:
        return ""
    others = []
    for c in entries:
        for s in c["tools"]:
            if s != slug and s not in others:
                others.append(s)
    links = ", ".join('<a href="%s.html">%s</a>' % (s, html.escape(names.get(s, s))) for s in others if s in names)
    if not links:
        return ""
    pages = []
    for c in entries:
        page = "-vs-".join(c["tools"])
        pair = " vs ".join(names.get(s, s) for s in c["tools"])
        other = [names.get(s, s) for s in c["tools"] if s != slug]
        label = "compared with %s" % " and ".join(other)
        pages.append('<a href="../compare/%s.html" title="%s">%s</a>'
                     % (page, html.escape(pair, quote=True), html.escape(label)))
    return ('<div class="box alt">\n      <h2>Looking for an alternative?</h2>\n'
            '      <p>This site reads it against %s. %s</p>\n    </div>\n'
            % (links, ("Both free plans are on one page: " if len(pages) == 1
                       else "Each pair has its own page: ")
               + ", ".join(pages) + "."))


def ld_breadcrumbs(items):
    """BreadcrumbList for the crumbs a page already shows. Nothing that is not on the page."""
    data = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(items)]}
    return ('<script type="application/ld+json">\n%s\n</script>\n'
            % json.dumps(data, indent=1, ensure_ascii=False))


# The vendor's own mark, only where the repo already holds the file. Nothing is drawn or
# fetched for a tool we have no mark for: that card carries the tool's name on the plate.
# Files this module reads: four of them, and each one is closed now - the marks file, the
# hand-pages list, the data files behind _data(), and the page read in pband_all(). tools_index.py,
# which this module imports, has one more of its own (its marks read), and that one is closed too.
# Counted separately: 4 here, 1 there, 5 in the import chain.
#
# They used to be left open. Nothing in the build noticed, because it exits before the garbage
# collector complains; a tool that imports these modules and keeps running (the lastmod stamp check
# does) saw one ResourceWarning per unclosed read.
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'marks.json'),
          encoding="utf-8") as _f:
    MARKS = json.load(_f)

# A page another agent has written by hand and committed is not ours to overwrite. The list lives in
# data/hand_pages.json because it has to survive a catalogue refresh: the catalogue is replaced wholesale
# when another agent ships a new copy, and a flag kept only there would be lost with it.
HAND_PAGES_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'hand_pages.json')
try:
    with open(HAND_PAGES_PATH, encoding="utf-8") as f:
        HAND_PAGES = set(json.load(f))
except (OSError, ValueError):
    HAND_PAGES = set()


SRC_DATE = re.compile(r'Read on the vendor.{0,400}?,\s*(\d{1,2} [A-Za-z]+ \d{4})', re.S)


def page_read_date(text):
    """The read date a tool page already carries, as an iso string, or None if it has none."""
    m = SRC_DATE.search(text)
    if not m:
        return None
    import datetime as _dt
    try:
        return _dt.datetime.strptime(m.group(1), "%d %B %Y").date().isoformat()
    except ValueError:
        return None


def band_html(slug, name, prefix=""):
    """The image band: the vendor's own mark, large, centred on the hero's dark gradient."""
    m = MARKS.get(slug) or {}
    f = m.get("file", "")
    if f and m.get("plate") == "none":
        return ('    <div class="cband bare"><img src="%sassets/%s" alt="%s"></div>\n'
                % (prefix, f, html.escape(name, quote=True)))
    if f:
        tile = ' on-dark' if m.get("tile") == "dark" else ''
        return ('    <div class="cband"><span class="plate%s"><img src="%sassets/%s" alt="%s"></span></div>\n'
                % (tile, prefix, f, html.escape(name, quote=True)))
    return ('    <div class="cband"><span class="cname">%s</span></div>\n' % html.escape(name))


def name_line(slug, name, prefix="", mark=True):
    """The name line: the vendor's own mark, with the name in text only when the mark is a symbol."""
    if not mark:
        return '    <div class="nm">%s</div>\n' % html.escape(name)
    m = MARKS.get(slug) or {}
    f = m.get("file", "")
    if f and m.get("kind") == "word":
        return ('    <div class="nm"><img class="ic word" src="%sassets/%s" alt="%s"></div>\n'
                % (prefix, f, html.escape(name, quote=True)))
    if f:
        return ('    <div class="nm"><img class="ic" src="%sassets/%s" alt="">%s</div>\n'
                % (prefix, f, html.escape(name)))
    return '    <div class="nm">%s</div>\n' % html.escape(name)


def name_line_band(slug, name, prefix=""):
    """The name line on a card that already carries the mark in the band above it.

    A symbol is repeated beside the name, because that is the mark the reader recognises.
    A wordmark is not repeated: it already spells the name, so the name line keeps the name in
    type and the band keeps the wordmark.
    """
    m = MARKS.get(slug) or {}
    f = m.get("file", "")
    if f and m.get("kind") == "sym":
        return ('    <div class="nm"><img class="ic" src="%sassets/%s" alt="">%s</div>\n'
                % (prefix, f, html.escape(name)))
    return '    <div class="nm">%s</div>\n' % html.escape(name)

def card_html(tool, section, relative=False, band=False):
    """A card written from the catalogue record, so it carries nothing the catalogue does not."""
    r = tool["record"]
    paid = ' paid' if r["free_plan"]["status"] == "none_listed" else ""
    sl = status_label(r)
    href = ("%s.html" if relative else "tools/%s.html") % tool["slug"]
    key = " ".join(dict.fromkeys(
        (r["name"] + " " + r["summary"] + " " + section["title"] + " " + r["slug"]).lower().replace("&", " ").split()))
    return (
        '  <a class="card%s" data-src="cat" data-name="%s" data-cat="%s" data-key="%s" data-kind="%s" data-status="%s" data-tags="" href="%s">\n'
        '%s'
        '    <div class="u-line">%s</div>\n'
        '    <div class="stl mono st-%s">%s</div>\n'
        '%s'
        '    <div class="tl">%s</div>\n'
        '    <div class="lim mono">%s</div>\n'
        '%s'
        '    <span class="u-pill">%s</span>\n'
        '    <span class="u-more">Read the page <span aria-hidden="true">\u2192</span></span>\n'
        '  </a>\n'
        % (paid, html.escape(r["slug"], quote=True), html.escape(section["title"], quote=True),
           html.escape(key, quote=True), section["id"], sl[1], href,
           band_html(r["slug"], r["name"], "../" if relative else "") if band else "",
           html.escape(read_day(r)), sl[2], html.escape(sl[0]),
           (name_line_band(r["slug"], r["name"], "../" if relative else "") if band
            else name_line(r["slug"], r["name"], "../" if relative else "", mark=True)),
           html.escape(r["summary"]),
           html.escape(free_line(r)),
           ('    <div class="warn mono">%s</div>\n' % html.escape(card_warn(r))) if card_warn(r) else "",
           html.escape(section["title"]))
    )


def all_link(sec):
    n = len(sec["tools"])
    return "See all %d in %s &rarr;" % (n, html.escape(sec["title"]))


# ------------------------------------------------------------------ tools.html

def ksecs_block():
    out = ['<div class="ksecs" style="margin-top:18px">']
    for sec in SECTIONS:
        out.append('  <section class="ksec" data-sect="%s">' % sec["id"])
        out.append('    <div class="sec-h"><h2>%s</h2><a class="seelink mono" href="tools/%s.html">%s</a></div>'
                   % (html.escape(sec["title"]), sec["file"], all_link(sec)))
        out.append('    <div class="grid">')
        for t in sec["tools"]:
            out.append(card_html(t, sec, band=True).rstrip("\n"))
        out.append('    </div>')
        out.append('  </section>')
    out.append('</div>')
    return "\n  ".join(out)


def chips_block(relative=False, current=None):
    total = sum(len(s["tools"]) for s in SECTIONS)
    out = ['<div class="chips" id="catChips" role="group" aria-label="Filter by category">']
    out.append('<button class="chip" type="button" data-tag="all" aria-pressed="%s">All <span class="cnum">%d</span></button>'
               % ("true" if current is None else "false", total))
    for sec in SECTIONS:
        label = html.escape(sec["title"])
        if relative:
            out.append('<a class="chip"%s href="%s.html">%s <span class="cnum">%d</span></a>'
                       % (' aria-pressed="true"' if sec["id"] == current else "", sec["file"], label, len(sec["tools"])))
        else:
            out.append('<button class="chip" type="button" data-tag="%s" aria-pressed="false">%s <span class="cnum">%d</span></button>'
                       % (sec["id"], label, len(sec["tools"])))
    out.append("</div>")
    return "\n  ".join(out)


def between(text, start, end, new):
    i = text.index(start) + len(start)
    j = text.index(end, i)
    return text[:i] + "\n  " + new + "\n  " + text[j:]


def ld_itemlist(section=None):
    """ItemList for the page's own list, in the order the page shows it.

    tools.html carries the whole directory; a section page carries that section's tools only. A tool
    page carries none: its subject is one tool, and a directory list there describes a list the page
    does not show."""
    items = []
    for sec in ([section] if section else SECTIONS):
        for t in sec["tools"]:
            items.append({"@type": "ListItem", "position": len(items) + 1,
                          "name": (t["record"]["name"] if t["record"] else t["slug"]),
                          "url": "https://freeplanlab.github.io/tools/%s.html" % t["slug"]})
    data = {"@context": "https://schema.org", "@type": "ItemList", "numberOfItems": len(items),
            "itemListElement": items}
    return '<script type="application/ld+json">\n%s\n</script>\n' % json.dumps(data, indent=1, ensure_ascii=False)


def status_chips_block():
    """The four situations, as filters, with counts from the records."""
    counts = {}
    for sec in SECTIONS:
        for t in sec["tools"]:
            if t["record"]:
                key = status_label(t["record"])[1]
                counts[key] = counts.get(key, 0) + 1
    rows = [("all", "All", sum(counts.values())), ("free", "Verified free", counts.get("free", 0)),
            ("nopub", "No published limit", counts.get("nopub", 0)),
            ("nofreeai", "Free plan, no free AI", counts.get("nofreeai", 0)),
            ("paid", "No free plan", counts.get("paid", 0)),
            ("paidnew", "No free plan for new accounts", counts.get("paidnew", 0)),
            ("unv", "Not verified", counts.get("unv", 0))]
    out = ['<div class="chips status" id="stChips" role="group" aria-label="Filter by plan status">']
    for key, label, n in rows:
        out.append('<button class="chip" type="button" data-status="%s" aria-pressed="%s">%s <span class="cnum">%d</span></button>'
                   % (key, "true" if key == "all" else "false", html.escape(label), n))
    out.append("</div>")
    return "\n  ".join(out)


def render_tools(src):
    text = src
    if "<!--ksecs:start-->" not in text:
        i = text.index('<div class="ksecs"')
        last = text.rindex("</section>", i)
        j = text.index("</div>", last) + len("</div>")
        text = text[:i] + "<!--ksecs:start-->\n" + text[i:j] + "\n<!--ksecs:end-->" + text[j:]
    text = between(text, "<!--ksecs:start-->", "<!--ksecs:end-->", ksecs_block())
    if "<!--chips:start-->" in text:
        text = between(text, "<!--chips:start-->", "<!--chips:end-->", chips_block())
    if "<!--status:start-->" not in text:
        i = text.index("<!--chips:end-->") + len("<!--chips:end-->")
        text = text[:i] + "\n<!--status:start--><!--status:end-->" + text[i:]
    text = between(text, "<!--status:start-->", "<!--status:end-->", status_chips_block())
    text = re.sub(r"<!--ldjson:start-->.*?<!--ldjson:end-->\n?", "", text, flags=re.S)
    text = text.replace("</head>", "<!--ldjson:start-->\n" + ld_itemlist() + "<!--ldjson:end-->\n</head>", 1)
    text = fix_counts(text)
    # 151 card marks on this page: the six the reader sees first stay eager, the rest wait
    text = lazy_after_first(add_img_dims(text), eager=6)
    return text


# --------------------------------------------------------------- section page

def section_page(src, sec):
    header = chrome(src, '<header class="site">', "</header>")
    footer = chrome(src, '<footer class="site">', "</footer>")
    n = len(sec["tools"])
    dates = []
    for t in sec["tools"]:
        if t["record"]:
            dates.append(t["record"]["free_plan"]["read_date"])
        elif t["card"]:
            m = re.search(r"Checked (\d{1,2} [A-Za-z]+ \d{4})", t["card"])
            if m:
                import datetime as _dt
                dates.append(_dt.datetime.strptime(m.group(1), "%d %B %Y").date().isoformat())
    newest = long_date(max(dates)) if dates else ""
    cards = "".join(card_html(t, sec, relative=True) for t in sec["tools"])
    # a tool that has closed keeps its page; the section it belonged to is the one natural place to
    # link it from, so the page is not left findable only through the sitemap
    closed_here = [r for r in CLOSED if (r.get("section") or "") == sec["id"]]
    closed_line = ""
    if closed_here:
        closed_line = ('  <p class="sect-sub" style="margin:18px 0 0">Closed, and kept for the record: %s.</p>\n'
                       % ", ".join('<a href="%s.html">%s</a>' % (r["slug"], html.escape(r["name"]))
                                   for r in closed_here))
    title = html.escape(sec["title"])
    page_title, desc = section_meta(sec, n)
    nv = sum(1 for t in sec["tools"] if t["record"] and t["record"]["free_plan"]["status"] == "verified")
    nf = sum(1 for t in sec["tools"] if t["record"] and t["record"]["free_plan"]["status"] == "free_no_ai")
    nn = sum(1 for t in sec["tools"] if t["record"] and t["record"]["free_plan"]["status"] == "none_listed")
    nu = n - nv - nf - nn
    parts = ["%d tools" % n, "%d with a verified free plan" % nv]
    if nf:
        parts.append("%d with a free plan and no free AI" % nf)
    if nn:
        parts.append("%d with no free plan" % nn)
    if nu:
        parts.append("%d not verified" % nu)
    counts_line = "Showing " + " &middot; ".join(parts) + "."
    page = (
        head(src, sec["file"], page_title, desc).replace(
            "</head>",
            ld_breadcrumbs([("FreePlan Lab", "https://freeplanlab.github.io/"),
                            ("Tools", "https://freeplanlab.github.io/tools.html"),
                            (sec["title"], "https://freeplanlab.github.io/tools/%s.html" % sec["file"])])
            + ld_itemlist(sec) + "</head>")
        + (PREVIEW_HEAD if sec["id"] == "video" else "")
        + "\n<body>\n" + MARK_SECTION % sec["id"] + "\n" + header + """
<main>
<div class="wrap hero" style="padding-top:46px">
  <div class="kicker mono"><span class="pulse"></span>%d %s</div>
  <h1>%s, and the free limit on each.</h1>
  <p class="lede">%s Where a free plan is verified, the amber line is what the vendor's own page says, and each tool's own page carries the date it was read. Where it is not verified, the card says so and no free-plan facts appear. Each tool keeps its own page.</p>

</div>
<div class="wrap">
  %s
  <div class="grid" style="margin-top:18px">
%s  </div>
  <p class="sect-sub mono" style="margin:14px 0 0"><!--counts--></p>
  <p class="sect-sub" style="margin:18px 0 0"><a href="../tools.html">Every tool, by section &rarr;</a></p>
</div>
</main>
""" % (n, title, title, html.escape(sec["blurb"]), chips_block(relative=True, current=sec["id"]), cards)
        + footer + "\n</body>\n</html>\n"
    ).replace("<!--counts-->", counts_line)
    page = lazy_after_first(add_img_dims(page), eager=6)
    if closed_line:
        page = page.replace('  <p class="sect-sub" style="margin:18px 0 0"><a href="../tools.html">Every tool, by section &rarr;</a></p>', closed_line + '  <p class="sect-sub" style="margin:18px 0 0"><a href="../tools.html">Every tool, by section &rarr;</a></p>', 1)
    return page


# ------------------------------------------------------------------ tool page

COMMERCIAL = {
    "allowed": "Allowed on the free plan, as the vendor's page states it.",
    "not_allowed": "Not allowed on the free plan, as the vendor's page states it.",
    "not_stated": "The page we read does not say.",
    "unverified": "Not checked yet.",
}


def says_the_same(lede, text, need=0.55):
    """True when the article's opening already carries the lede: most of the lede's
    distinctive words appear in the first 300 characters of the article. Used on the
    preview page, where a lede repeating the first paragraph reads as a stutter."""
    stems = {w[:5] for w in re.findall(r"[a-z0-9][a-z0-9\-]{3,}", lede.lower())}
    if not stems:
        return False
    head = text[:300].lower()
    return sum(1 for w in stems if w in head) / len(stems) >= need


def _img_size(path):
    """Width and height read from a JPEG/PNG header, so a capture that is already square can be
    laid out to fit a phone instead of scrolling sideways like a wide one."""
    try:
        with open(path, "rb") as f:
            data = f.read(262144)
    except OSError:
        return None
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return (int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big"))
    if data[:5] == b"<svg " or b"<svg" in data[:200]:
        head = data[:2000].decode("utf-8", "replace")
        m = re.search(r'<svg[^>]*\bwidth="([\d.]+)(?:px)?"[^>]*\bheight="([\d.]+)(?:px)?"', head)
        if m:
            return (int(float(m.group(1))), int(float(m.group(2))))
        m = re.search(r'viewBox="([\d.\- ]+)"', head)
        if m:
            parts = m.group(1).split()
            if len(parts) == 4:
                return (int(float(parts[2])), int(float(parts[3])))
        return None
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        chunk = data[12:16]
        if chunk == b"VP8X":  # canvas size, 24-bit little endian, minus one
            return (int.from_bytes(data[24:27], "little") + 1, int.from_bytes(data[27:30], "little") + 1)
        if chunk == b"VP8 ":  # lossy frame header
            i = data.find(b"\x9d\x01\x2a", 12)
            if i > 0:
                w = int.from_bytes(data[i + 3:i + 5], "little") & 0x3FFF
                h = int.from_bytes(data[i + 5:i + 7], "little") & 0x3FFF
                return (w, h)
            return None
        if chunk == b"VP8L":  # lossless: 14 bits width-1 then 14 bits height-1
            bits = int.from_bytes(data[21:25], "little")
            return ((bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1)
        return None
    i, n = 2, len(data)
    while i + 9 < n:
        if data[i] != 0xFF:
            i += 1
            continue
        m = data[i + 1]
        if m in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            return (int.from_bytes(data[i + 7:i + 9], "big"), int.from_bytes(data[i + 5:i + 7], "big"))
        if m == 0xD8 or m == 0xD9 or 0xD0 <= m <= 0xD7:
            i += 2
            continue
        i += 2 + int.from_bytes(data[i + 2:i + 4], "big")
    return None


def add_img_dims(text, prefix=""):
    """Put width and height on every image whose file is in the repo.

    A browser that knows the box before the bytes arrive reserves the space, so the grid does not
    jump as the marks land (the layout shift the phone saw on the tools page)."""
    def fix(m):
        tag = m.group(0)
        if " width=" in tag and " height=" in tag:
            return tag
        src = re.search(r'src="([^"]+)"', tag)
        if not src:
            return tag
        rel = src.group(1)
        if rel.startswith(("http", "data:")):
            return tag
        path = os.path.normpath(os.path.join(ROOT, rel.replace("../", "")))
        size = _img_size(path) if os.path.exists(path) else None
        if not size:
            return tag
        return tag.replace("<img", '<img width="%d" height="%d"' % size, 1)
    return re.sub(r"<img\b[^>]*>", fix, text)


def lazy_after_first(text, eager=6):
    """Let everything below the first screens load when it is reached.

    The first images stay eager: they are what the reader is looking at, and a lazy hero makes the
    page feel slower, not faster."""
    seen = [0]

    def fix(m):
        tag = m.group(0)
        if "loading=" in tag:
            return tag
        seen[0] += 1
        if seen[0] <= eager:
            return tag
        return tag[:-1].rstrip("/") + ' loading="lazy" decoding="async">'
    return re.sub(r"<img\b[^>]*>", fix, text)


def shots_block(guide, anchor="end"):
    """Real captures of the tool itself, placed under the paragraph each one illustrates.
    A shot names its anchor (summary, limits, allowance, table or end) and may carry the
    sentence that introduces it."""
    shots = [x for x in ((guide or {}).get("shots") or [])
             if x.get("src") and (x.get("after") or "end") == anchor]
    if not shots:
        return ""
    out = []
    for sh in shots:
        lead = ('  <p>%s</p>\n' % html.escape(sh["text"])) if sh.get("text") else ""
        when = ('<span class="cap-date">Captured %s</span>' % html.escape(long_date(sh["date"]))) if sh.get("date") else ""
        size = _img_size(os.path.join(ROOT, sh["src"].replace("../", "", 1)))
        sq = " sq" if size and abs(size[0] - size[1]) <= max(size) * 0.02 else ""
        out.append('  <figure class="shot%s">%s<img src="%s" alt="%s" loading="lazy">'
                   '<figcaption>%s%s</figcaption></figure>\n'
                   % (sq, lead, html.escape(sh["src"], quote=True),
                      html.escape(sh.get("alt") or sh.get("caption") or "", quote=True),
                      html.escape(sh.get("caption") or ""), when))
    return "".join(out)


def table_block(guide):
    """A guide's numbers table: its own head row, rows, caption and source line, in the site's
    own table style. Empty when the guide carries no rows."""
    tb = (guide or {}).get("table") or {}
    if not tb.get("rows"):
        return ""
    head_cells = "".join("<th>%s</th>" % html.escape(str(h)) for h in (tb.get("head") or ["", ""]))
    body_rows = "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % html.escape(str(c)) for c in row)
                        for row in tb["rows"])
    cap = ('    <p>%s</p>\n' % html.escape(tb["caption"])) if tb.get("caption") else ""
    src_line = ('    <p class="src mono">%s</p>\n' % html.escape(tb["source"])) if tb.get("source") else ""
    return ('  <div class="box">\n    <h2>%s</h2>\n%s    <table class="cmp">\n      <thead><tr>%s</tr></thead>\n'
            '      <tbody>%s</tbody>\n    </table>\n%s  </div>\n'
            % (html.escape(tb.get("title") or "The numbers"), cap, head_cells, body_rows, src_line))


def short_video_page(src, sec, tool):
    """A video tool page in the short shape: what the tool is and what you can finish on the
    free plan, up to three limit lines, the video, then the tool's own link."""
    r = tool["record"]
    header = chrome(src, '<header class="site">', "</header>")
    footer = chrome(src, '<footer class="site">', "</footer>")
    fp = r["free_plan"]
    guide = load_guide(r)
    meta = load_guide_meta(r)
    extra = sidecar_shots(r)
    if extra:
        guide = dict(guide or {})
        guide["shots"] = (guide.get("shots") or []) + extra
    date = long_date(fp["read_date"])
    name = html.escape(r["name"])
    vendor = html.escape(r["vendor"])
    verified = fp["status"] == "verified" and bool(fp["facts"])
    v2 = True  # the design system is on every page now

    # the paragraph: what the tool is, and what you can finish with it on the free plan
    if guide:
        text = " ".join(x.strip() for x in (guide.get("summary"), guide.get("finish")) if x and x.strip())
    else:
        text = r["summary"].strip()
        if verified:
            text += " Its own page lists a free plan, read on %s; the limits that decide what you can finish are below." % date
        elif fp["status"] == "free_no_ai":
            text += (" Its own page lists a free plan for the product, and no free AI allowance on it. "
                     "What it does state is below.")
        elif fp["status"] == "none_listed":
            text += " Its own page lists no free plan, so there is no free route to finish anything there."
        else:
            text += " We have not confirmed a free plan for it, so this page claims none."

    # every one-line limit the vendor's own page supports
    if guide and guide.get("limits"):
        limits = [str(x).strip() for x in guide["limits"] if str(x).strip()]
    elif verified:
        limits = [f.strip() for f in fp["facts"] if f.strip()]
    elif fp["status"] == "free_no_ai":
        limits = [f.strip() for f in (fp.get("facts") or []) if str(f).strip()]
    elif fp["status"] == "none_listed":
        limits = ["%s, read on %s." % (fp.get("label") or "No free plan on the vendor's own page", date)]
    else:
        limits = []

    # commercial use decides whether the tool can be used for work: it stays in the three lines
    cu = r.get("commercial_use") or {}
    covered = ("commercial", "personal use", "paid work", "business use")
    already = any(any(k in str(x).lower() for k in covered) for x in limits)
    # a rights sentence only makes sense where a free plan exists: on a tool with no free plan
    # the rights belong to subscribers, and the record's own note says so
    no_free_plan = fp["status"] == "none_listed" and not verified
    if (cu.get("status") or "") == "not_allowed" and not already:
        note = (cu.get("note") or "").strip()
        if note:
            line = "Commercial use: " + note
        elif no_free_plan:
            line = ""
        else:
            line = "Commercial use is not included on the free plan."
        if line:
            limits = limits + [line]
    elif (cu.get("status") or "") == "not_stated" and cu.get("show_note") and (cu.get("note") or "").strip() and not already:
        # a record that states what the page does say (and does not claim a permission) prints it
        # with the document, the day it was read and the address, like every other claim here
        line = "Commercial use: " + cu["note"].strip()
        tail = [x for x in ((cu.get("doc") or "").strip(),
                            ("read on " + long_date(cu["read_date"])) if (cu.get("read_date") or "").strip() else "")
                if x]
        if tail:
            line += " " + ", ".join(tail)
        if (cu.get("source_url") or "").strip():
            line += ": " + cu["source_url"].strip()
        limits = limits + [line]
    elif (cu.get("status") or "") == "allowed" and not already:
        # the record's note carries the clause the vendor actually wrote: print it, and keep its
        # capital letters, rather than a fixed sentence that would throw the quotation away
        note = (cu.get("note") or "").strip()
        if note:
            limits = limits + ["Commercial use: " + note]
        elif not no_free_plan:
            limits = limits + ["Commercial use is allowed on the free plan, as the vendor states it."]

    warn = ""
    for wr in (r.get("output_restrictions") or []):
        text = (wr.get("text") or "").strip()
        if not text:
            continue
        wsrc = wr.get("source_url") or ""
        read = long_date(wr["read_date"]) if wr.get("read_date") else ""
        dated = (" The vendor's article is dated %s." % long_date(wr["source_dated"])) if wr.get("source_dated") else ""
        warn += ("  <p class=\"warnbox\"><b>The vendor&rsquo;s own words, read on %s:</b> %s%s "
                 "<a href=\"%s\" target=\"_blank\" rel=\"noopener\">Source</a></p>\n"
                 % (read, html.escape(text), dated, html.escape(wsrc, quote=True)))

    limits_html = ""
    if limits:
        limits_html = '  <ul class="limits">\n' + "".join(
            "    <li>%s</li>\n" % html.escape(x) for x in limits) + "  </ul>\n"

    separate = ""
    allowance = (guide or {}).get("separate_allowance") or {}
    if verified and all(allowance.get(key) for key in ("label", "text", "source_url", "read_date")):
        separate = ('    <p><b>%s:</b> %s</p>\n'
                    '    <p class="src mono"><a href="%s" target="_blank" rel="noopener">%s source</a>, read %s.</p>\n'
                    % (html.escape(allowance["label"]), html.escape(allowance["text"]),
                       html.escape(allowance["source_url"], quote=True), html.escape(allowance["label"]),
                       html.escape(long_date(allowance["read_date"]))))

    out = outbound_block(r, meta)
    o = r.get("outbound") or {}
    aff = (o.get("kind") or "official").lower() == "affiliate"
    # an affiliate record normally replaces the Open button with the disclosure line; when the record
    # asks for both, the button earns too, and says sponsored
    visit_url = (o.get("url") if aff and o.get("url") else r["official_url"])
    visit_rel = "noopener sponsored" if aff else "noopener"
    button = ('  <div class="visit"><a class="visitbtn" href="%s" target="_blank" rel="%s">Open %s '
              '<span class="arw" aria-hidden="true">&#8599;</span></a></div>\n'
              % (html.escape(visit_url, quote=True), visit_rel, name))
    if not out:
        out = button

    extras = ""
    ex = (guide or {}).get("extra_sources") or []
    if ex:
        links = ", ".join('<a href="%s" target="_blank" rel="noopener">%s</a>'
                          % (html.escape(u, quote=True), html.escape(u)) for u in ex)
        extras = ('    <p class="src mono">Also read on the vendor&rsquo;s own pages on %s: %s.</p>\n'
                  % (date, links))

    table_html = table_block(guide)

    limit_said = (fp.get("card_line") or "").strip().rstrip(".")
    if not limit_said and fp.get("facts"):
        limit_said = short(fp["facts"][0], 130).rstrip(".")
    if verified:
        said = (limit_said[:1].upper() + limit_said[1:] + ". ") if limit_said else "Yes, on the vendor's own page. "
        desc = "Is %s free? %sRead on %s's own page, %s." % (r["name"], said, r["vendor"], date)
    elif fp["status"] in ("free_no_ai", "none_listed"):
        desc = free_plan_desc(r, date)
    else:
        desc = "Is %s free? Not verified: the page we read on %s did not confirm a free plan." % (r["name"], date)
    ld = ld_breadcrumbs([
        ("FreePlan Lab", "https://freeplanlab.github.io/"),
        ("Tools", "https://freeplanlab.github.io/tools.html"),
        (sec["title"], "https://freeplanlab.github.io/tools/%s.html" % sec["file"]),
        (r["name"], "https://freeplanlab.github.io/tools/%s.html" % r["slug"]),
    ])
    stops = ""
    line = stops_line(r)
    if line:
        stops = ('  <div class="box stops">\n      <h2>What stops you first</h2>\n      <p>%s</p>\n    </div>\n'
                 % html.escape(line))
    fw = freshness(fp["read_date"])
    fresh = (" &middot; " + fw) if fw else ""
    if verified:
        gl = "What the free plan gives you"
    elif fp["status"] in ("free_no_ai", "none_listed"):
        gl = fp.get("label") or ("Free plan, no free AI" if fp["status"] == "free_no_ai"
                                 else "No free plan on the vendor's own page")
    else:
        gl = "No free-plan claim"
    return (
        head(src, r["slug"], "Is %s free?" % r["name"], desc).replace("</head>", ld + "</head>")
        + "\n<body>\n" + MARK_GENERATED % r["slug"] + "\n" + header + """
<main>
<div class="wrap">
  <div class="crumbs mono"><a href="../index.html">FreePlan Lab</a> / <a href="../tools.html">Tools</a> / <a href="%(secfile)s.html">%(sectitle)s</a> / %(name)s</div>
  <div class="toolhead">
    <div class="mono amber">%(sectitle)s</div>
    <h1>Is %(name)s free?</h1>
%(sf)s  </div>
  <section class="notes guide" id="guide" lang="en" dir="ltr">
    <h2 class="gl">%(gl)s</h2>
    <p>%(text)s</p>
%(fig_summary)s%(limits)s%(fig_limits)s%(warn)s    <p class="src mono">Read on the vendor&rsquo;s own page: <a href="%(src_url)s" target="_blank" rel="noopener">%(src_label)s</a>, %(date)s%(fresh)s.</p>
%(extras)s%(separate)s%(fig_allowance)s  </section>
%(stops)s
%(table)s%(fig_table)s%(fig_end)s%(video)s%(alts)s%(out)s  <p class="sect-sub" style="margin:26px 0 0"><a href="%(secfile)s.html">%(alllink)s</a> &nbsp;&middot;&nbsp; <a href="../tools.html">Every tool, by section &rarr;</a></p>
</div>
</main>
""" % {
            "secfile": sec["file"],
            "sectitle": html.escape(sec["title"]),
            "name": name,
            "date": date,
            "sf": ("" if text.startswith(r["summary"].strip()) or (v2 and says_the_same(r["summary"], text))
                   else '    <p class="sf">%s</p>\n' % html.escape(r["summary"])),
            "text": html.escape(text),
            "limits": limits_html,
            "warn": warn,
            "separate": separate,
            "table": table_html,
            "extras": extras,
            "fig_summary": shots_block(guide, "summary"),
            "fig_limits": shots_block(guide, "limits"),
            "fig_allowance": shots_block(guide, "allowance"),
            "fig_table": shots_block(guide, "table"),
            "fig_end": shots_block(guide, "end"),
            "src_url": html.escape(fp["source_url"], quote=True),
            "src_label": html.escape(fp["source_url"]),
            "fresh": fresh,
            "video": video_block(r, meta),
            "out": out,
            "alllink": all_link(sec),
            "gl": html.escape(gl),
            "stops": stops,
            "alts": alternatives(r),
        }
        + footer + "\n</body>\n</html>\n"
    )


def tool_page(src, sec, tool):
    r = tool["record"]
    header = chrome(src, '<header class="site">', "</header>")
    footer = chrome(src, '<footer class="site">', "</footer>")
    fp = r["free_plan"]
    guide = load_guide(r)
    meta = load_guide_meta(r)
    date = long_date(fp["read_date"])
    src_url = html.escape(fp["source_url"], quote=True)
    src_label = html.escape(fp["source_url"])
    name = html.escape(r["name"])
    vendor = html.escape(r["vendor"])
    verified = fp["status"] == "verified" and bool(fp["facts"])

    if verified:
        answer = ("Yes, on %s's own page: it lists a free plan, read on %s. The limits it states are "
                  "below, in our words, and nothing else is claimed about it." % (vendor, date))
        facts = "".join("      <li>%s</li>\n" % html.escape(f) for f in fp["facts"])
        free_box = (
            '<div class="box">\n      <h2>What the free plan gives you</h2>\n      <ul>\n%s      </ul>\n'
            '      <p class="src mono">Read on the vendor\'s own page: <a href="%s" target="_blank" rel="noopener">%s</a>, %s%s.</p>\n    </div>'
            % (facts, src_url, src_label, date, fresh)
        )
        fig = (guide or {}).get("stat_fig") or short(fp["facts"][0], 70)
        sub = ((guide or {}).get("stat_sub") or "").strip()
        stat = ('  <div class="stat">\n    <div class="fig">%s</div>\n'
                '    <div class="sub">%s</div>\n  </div>\n'
                % (html.escape(fig), html.escape(sub))) if sub else ""
    elif fp["status"] == "none_listed":
        answer = ("No free plan. %s's own page, read on %s, lists no free plan, so this page shows no "
                  "free-plan facts and no free route." % (vendor, date))
        listed = fp.get("facts") or []
        if listed:
            free_box = (
                '<div class="box no">\n      <h2>No free plan listed</h2>\n'
                '      <p>%s\'s own page was read on %s and lists no free plan. What it does list:</p>\n'
                '      <ul>\n%s      </ul>\n    </div>'
                % (vendor, date, "".join("        <li>%s</li>\n" % html.escape(f) for f in listed))
            )
        else:
            free_box = (
                '<div class="box no">\n      <h2>No free plan listed</h2>\n'
                '      <p>%s\'s own page was read on %s and lists no free plan, so nothing on this page '
                'assumes a free route. The tool stays listed because the tool itself is real.</p>\n    </div>'
                % (vendor, date)
            )
        stat = ""
    else:
        answer = ("Not verified. We read %s on %s and did not confirm a free plan there, so this page "
                  "shows no free-plan facts and makes no claim about one." % (src_label, date))
        stat = ""
        free_box = (
            '<div class="box no">\n      <h2>No free-plan claim</h2>\n'
            '      <p>Nothing here says the free plan is free or that it is not. The page we read was '
            '<a href="%s" target="_blank" rel="noopener">%s</a>, on %s, and it did not settle the question. '
            'The tool stays listed because the tool itself is real; the free-plan line waits for a page that states it.</p>\n    </div>'
            % (src_url, src_label, date)
        )
        stat = ""

    also = ""
    if r.get("also_in"):
        names = [html.escape(next((s["title"] for s in SECTIONS if s["id"] == x), x)) for x in r["also_in"]]
        also = ('<div class="box">\n      <h2>Also does</h2>\n      <p>%s work as well: %s.</p>\n    </div>\n    '
                % (name, ", ".join(names)))

    limit_said = (fp.get("card_line") or "").strip().rstrip(".")
    if not limit_said and fp.get("facts"):
        limit_said = short(fp["facts"][0], 130).rstrip(".")
    if verified:
        said = (limit_said[:1].upper() + limit_said[1:] + ". ") if limit_said else "Yes, on the vendor's own page. "
        desc = "Is %s free? %sRead on %s's own page, %s." % (r["name"], said, r["vendor"], date)
    elif fp["status"] in ("free_no_ai", "none_listed"):
        desc = free_plan_desc(r, date)
    else:
        desc = "Is %s free? Not verified: the page we read on %s did not confirm a free plan." % (r["name"], date)
    ld = ld_breadcrumbs([
        ("FreePlan Lab", "https://freeplanlab.github.io/"),
        ("Tools", "https://freeplanlab.github.io/tools.html"),
        (sec["title"], "https://freeplanlab.github.io/tools/%s.html" % sec["file"]),
        (r["name"], "https://freeplanlab.github.io/tools/%s.html" % r["slug"]),
    ])
    stops = ""
    line = stops_line(r)
    if line:
        stops = ('  <div class="box stops">\n      <h2>What stops you first</h2>\n      <p>%s</p>\n    </div>\n'
                 % html.escape(line))
    fw = freshness(fp["read_date"])
    fresh = (" &middot; " + fw) if fw else ""
    page = (
        head(src, r["slug"], "Is %s free?" % r["name"], desc).replace("</head>", ld + "</head>")
        + "\n<body>\n" + MARK_GENERATED % r["slug"] + "\n" + header + """
<main>
<div class="wrap">
  <div class="crumbs mono"><a href="../index.html">FreePlan Lab</a> / <a href="../tools.html">Tools</a> / <a href="%(secfile)s.html">%(sectitle)s</a> / %(name)s</div>
  <div class="toolhead">
    <div class="mono amber">%(sectitle)s</div>
    <h1>Is %(name)s free?</h1>
    <p class="sf">%(summary)s</p>
  </div>
  <div class="answer">
    <div class="lbl mono">The short answer</div>
    <p>%(answer)s</p>
  </div>
%(stops)s%(fig_summary)s%(stat)s  <div class="cols">
    %(freebox)s
    <div class="box">
      <h2>Commercial use</h2>
      <p>%(commercial)s%(commercialnote)s</p>
    </div>
  </div>
%(guide)s%(video)s%(outbound)s  <div class="cols">
    <div class="box">
      <h2>The tool</h2>
      <p>%(name)s by %(vendor)s.%(origin)s</p>
    </div>
    %(also)s%(alts)s</div>
%(visit)s  <p class="sect-sub" style="margin:26px 0 0"><a href="%(secfile)s.html">%(alllink)s</a> &nbsp;&middot;&nbsp; <a href="../tools.html">Every tool, by section &rarr;</a></p>
</div>
</main>
""" % {
            "secfile": sec["file"],
            "sectitle": html.escape(sec["title"]),
            "name": name,
            "date": date,
            "summary": html.escape(r["summary"]),
            "answer": answer,
            "fig_summary": shots_block(guide, "summary"),
            "stat": stat,
            "freebox": free_box,
            "commercial": html.escape(r["commercial_use"].get("note") or "")
            or COMMERCIAL.get(r["commercial_use"]["status"], COMMERCIAL["unverified"]),
            "commercialnote": "",
            "vendor": vendor,
            "origin": "",
            "also": also,
            "alts": alternatives(r),
            "stops": stops,
            "official": html.escape(r["official_url"], quote=True),
            # an affiliate record sends the Open button through the affiliate link, and marks it sponsored
            "visit_url": html.escape((r.get("outbound") or {}).get("url") or r["official_url"], quote=True)
            if (r.get("outbound") or {}).get("kind", "official").lower() == "affiliate" else html.escape(r["official_url"], quote=True),
            "visit_rel": "noopener sponsored" if (r.get("outbound") or {}).get("kind", "official").lower() == "affiliate" else "noopener",
            "guide": guide_block(guide, r),
            "video": video_block(r, meta),
            "outbound": "" if (r.get("outbound") or {}).get("kind", "official").lower() == "affiliate" else outbound_block(r, meta),
            "visit": (outbound_block(r, meta) if (r.get("outbound") or {}).get("kind", "official").lower() == "affiliate"
                      else '  <div class="visit"><a class="visitbtn" href="%s" target="_blank" rel="%s">Open %s '
                           '<span class="arw" aria-hidden="true">&#8599;</span></a></div>\n'
                           % (html.escape((r.get("outbound") or {}).get("url") or r["official_url"], quote=True),
                              "noopener", html.escape(r["name"]))),
            "alllink": all_link(sec),
        }
        + footer + "\n</body>\n</html>\n"
    )
    return page


def closed_tool_page(src, sec, tool):
    """The page of a tool whose service has closed.

    It carries no free-plan claim, no read date and no outbound link, because there is no
    vendor page left to read. The page stays up so anything that already links to it lands
    on the truth instead of a 404.
    """
    r = tool["record"]
    header = chrome(src, '<header class="site">', "</header>")
    footer = chrome(src, '<footer class="site">', "</footer>")
    name = html.escape(r["name"])
    vendor = html.escape(r["vendor"])
    closed = r.get("closed") or {}
    body = html.escape(closed.get("text") or "The service has closed.")
    same = (r.get("vendor") or "").strip().lower() == (r.get("name") or "").strip().lower()
    what = (closed.get("what") or "").strip()
    byline = "%s%s.%s%s" % (
        name,
        "" if same else " by %s" % vendor,
        "" if not what else " " + html.escape(what),
        "",
    )
    desc = "%s The service has closed, so there is no free plan to check and no page to open." % r["summary"]
    return (
        head(src, r["slug"], "%s has closed" % r["name"], desc)
        + "\n<body>\n" + MARK_GENERATED % r["slug"] + "\n" + header + """
<main>
<div class="wrap">
  <div class="crumbs mono"><a href="../index.html">FreePlan Lab</a> / <a href="../tools.html">Tools</a> / <a href="%(secfile)s.html">%(sectitle)s</a> / %(name)s</div>
  <div class="toolhead">
    <div class="mono amber">%(sectitle)s</div>
    <h1>%(name)s has closed</h1>
    <p class="sf">%(summary)s</p>
  </div>
  <div class="answer">
    <div class="lbl mono">The short answer</div>
    <p>No. %(name)s is no longer available, so there is no free plan to check. This page shows no free-plan facts and no read date, because there is no vendor page left to read.</p>
  </div>
  <div class="cols">
    <div class="box no">
      <h3>What happened</h3>
      <p>%(body)s</p>
    </div>
    <div class="box">
      <h3>The tool</h3>
      <p>%(byline)s</p>
    </div>
  </div>
  <p class="sect-sub" style="margin:26px 0 0"><a href="%(secfile)s.html">%(alllink)s</a> &nbsp;&middot;&nbsp; <a href="../tools.html">Every tool, by section &rarr;</a></p>
</div>
</main>
""" % {
            "secfile": sec["file"],
            "sectitle": html.escape(sec["title"]),
            "name": name,
            "vendor": vendor,
            "origin": "",
            "summary": html.escape(r["summary"]),
            "body": body,
            "byline": byline,
            "alllink": all_link(sec),
        }
        + footer + "\n</body>\n</html>\n"
    )

# A section whose name does not read well with "tools" after it keeps its own page title.
# A section page's title and description. The description used to be built from the section title
# alone ("19 Video, each with what its vendor's own page says about the free plan"), which read as a
# broken sentence in every search result. Both are now written per section, in the same shape:
# what the page holds, how many, and the promise that every limit is dated.
SECTION_META = {
    "video": ("Free AI video tools",
              "Every free video AI plan on one page: {n}, what each vendor's own page says about the free plan, and the day it was read."),
    "image": ("Free AI image tools",
              "Every free image AI plan on one page: {n}, what each vendor's own page says about the free plan, and the day it was read."),
    "voice": ("Free AI voice and audio tools",
              "Every free voice and audio AI plan on one page: {n}, what each vendor's own page says about the free plan, and the day it was read."),
    "music": ("Free AI music tools",
              "Every free music AI plan on one page: {n}, what each vendor's own page says about the free plan, and the day it was read."),
    "coding": ("Free AI coding tools",
               "Every free coding and app-building AI plan on one page: {n}, what each vendor's own page says about the free plan, and the day it was read."),
    "assistants": ("Free AI assistants and chatbots",
                   "Every free assistant and chatbot plan on one page: {n}, what each vendor's own page says about the free plan, and the day it was read."),
    "search": ("Free AI search and research tools",
               "Every free search and research AI plan on one page: {n}, what each vendor's own page says about the free plan, and the day it was read."),
    "editing": ("Free AI video and audio editors",
                "Every free video and audio editing plan on one page: {n}, what each vendor's own page says about the free plan, and the day it was read."),
    "design": ("Free AI design tools",
               "Every free design AI plan on one page: {n}, what each vendor's own page says about the free plan, and the day it was read."),
    "transcription": ("Free AI transcription tools",
                      "Every free transcription plan on one page: {n}, what each vendor's own page says about the free plan, and the day it was read."),
    "writing": ("Free AI writing tools",
                "Every free writing AI plan on one page: {n}, what each vendor's own page says about the free plan, and the day it was read."),
    "presentations": ("Free AI presentation tools",
                      "Every free presentation AI plan on one page: {n}, what each vendor's own page says about the free plan, and the day it was read."),
    "automation": ("Free AI automation tools",
                   "Every free automation plan on one page: {n}, what each vendor's own page says about the free plan, and the day it was read."),
    "3d": ("Free 3D AI tools",
           "Every free 3D AI plan on one page: {n}, what each vendor's own page says about the free plan, and the day it was read."),
    "arenas": ("Free AI websites and arenas",
               "Every free AI model site and arena on one page: {n}, what each vendor's own page says about the free plan, and the day it was read."),
}


def section_meta(sec, n):
    """The section page's title and description, with its own tool count."""
    count = "%d tool" % n if n == 1 else "%d tools" % n
    title, template = SECTION_META.get(
        sec["id"],
        ("Free %s tools" % sec["title"],
         "Every free %s plan on one page: {n}, what each vendor's own page says about the free plan, "
         "and the day it was read." % sec["title"].lower()))
    return title, template.format(n=count)

GUIDES = os.path.join(ROOT, "data", "guides")
SHOTS = os.path.join(ROOT, "data", "shots")


def sidecar_shots(record):
    """Captures for a page that carries no written guide: its own file under data/shots,
    so a real picture of the tool can sit on the page without inventing a guide for it."""
    path = os.path.join(SHOTS, record["slug"] + ".json")
    if not os.path.exists(path):
        return []
    try:
        return json.loads(read(path)).get("shots") or []
    except ValueError:
        return []

# Design preview on one page until the shape is approved: one typeface, one heading treatment.
PREVIEW_SLUGS = {"pixverse"}

# Design v2 preview: a lit, dark surface on one page until the shape is approved.
REDESIGN_SLUGS = {"free-ai"}
REDESIGN_HEAD = ('\n<link rel="preload" href="../assets/fonts/inter-var.woff2" as="font" type="font/woff2" crossorigin>')
REDESIGN_JS = """
<script>
(function(){
  var els=document.querySelectorAll('main figure.shot,main .box,main section.guide>p,main .limits li,main .vidframe');
  if(!('IntersectionObserver' in window)||!els.length){return}
  var io=new IntersectionObserver(function(es){es.forEach(function(e){
    if(e.isIntersecting){e.target.classList.add('in');io.unobserve(e.target)}})},
    {rootMargin:'0px 0px -6% 0px',threshold:0.06});
  els.forEach(function(e,i){e.classList.add('reveal');
    e.style.transitionDelay=(Math.min(i,5)*45)+'ms';io.observe(e)});
})();
</script>
"""
PREVIEW_HEAD = ('\n<link rel="preload" href="../assets/fonts/inter-var.woff2" as="font" type="font/woff2" crossorigin>'
                '\n<link rel="stylesheet" href="../assets/design-preview.css?v=10">')
LATIN = re.compile(r"[A-Za-z][A-Za-z0-9 ._/+&#39;-]{2,}")


def load_guide_meta(record):
    """The tool's guide file as data: its video and affiliate link are useful even when the
    written guide itself is not rendered."""
    path = record.get("guide_path")
    full = os.path.join(ROOT, path) if path else os.path.join(GUIDES, record["slug"] + ".json")
    if not os.path.exists(full):
        return None
    try:
        return json.loads(read(full))
    except ValueError:
        return None


def load_guide(record):
    """The written guide, only when it is in English: the site is English, so a guide in
    another language stays off the page until its English version arrives."""
    guide = load_guide_meta(record)
    if not guide or not str(guide.get("lang") or "").lower().startswith("en"):
        return None
    return guide


def ltr(text):
    """Keep English interface names and copyable prompts legible inside an RTL paragraph."""
    out = html.escape(text or "")
    return LATIN.sub(lambda m: '<span dir="ltr" class="en">%s</span>' % m.group(0), out)


def label(text):
    return ('<span class="mono amber en" dir="ltr" lang="en" style="display:block;margin:0">%s</span>'
            % html.escape(text))


def esc(text):
    """Plain page text. The guide is English, so nothing needs a language wrapper."""
    return html.escape(text or "")


def guide_label(text):
    """A guide section label: its own heading line, with space above and below it."""
    return ('<h4 class="mono amber en" style="display:block;margin:24px 0 10px;font-size:12px;'
            'letter-spacing:.16em;text-transform:uppercase">%s</h4>' % esc(text))


def guide_block(guide, record):
    """The short block: what the tool is and what you can finish on the free plan, then at most
    three one-line limits the vendor's own page supports. No steps, no prerequisites, no
    troubleshooting: the video carries the detail."""
    if not guide or guide.get("steps"):
        return ""  # the old long guide shape is never rendered
    body = (guide.get("summary") or guide.get("what_it_is") or "").strip()
    finish = (guide.get("finish") or guide.get("result") or "").strip()
    text = " ".join(x for x in (body, finish) if x)
    if not text:
        return ""
    fp = guide.get("free_plan") or {}
    limits = [l for l in (guide.get("limits") or fp.get("limits") or []) if str(l).strip()]
    if record["free_plan"]["status"] != "verified":
        limits = []  # no quota on a page whose free plan is not verified
    parts = ['  <section class="notes guide" id="guide" lang="en" dir="ltr">',
             "    <p>%s</p>" % esc(text)]
    parts.append(shots_block(guide, "summary"))
    if limits:
        parts.append('    <ul class="limits">')
        for item in limits:
            parts.append("      <li>%s</li>" % esc(item))
        parts.append("    </ul>")
    parts.append(shots_block(guide, "limits"))
    parts.append("  </section>\n")
    return "\n".join(parts)


def video_block(record, guide):
    """The channel's own episode: only a published or scheduled video of this tool, never a roundup."""
    v = record.get("video") or {}
    if (v.get("status") or "none").lower() in ("", "none"):
        # the guide data can still say an episode is scheduled or coming, which plays nothing
        g = (guide or {}).get("video") or {}
        if (g.get("status") or "").lower() in ("coming_soon", "scheduled"):
            v = g
    status = (v.get("status") or "none").lower()
    url = v.get("url") or ""
    if status == "coming_soon":
        return ('  <div class="visit" style="display:block"><p class="sect-sub" style="margin:0">%s '
                '<b>The episode for %s is coming.</b> Nothing is played here until it is out.</p></div>\n'
                % (label("The video"), html.escape(record["name"])))
    if status == "scheduled":
        when = v.get("scheduled_for") or v.get("date") or v.get("publish_at") or ""
        return ('  <div class="visit" style="display:block"><p class="sect-sub" style="margin:0">%s '
                '<b>Scheduled%s, not public yet.</b> The player appears here once the episode is live.</p></div>\n'
                % (label("The video"), (" for " + html.escape(str(when))) if when else ""))
    if status != "published" or not url:
        return ""
    ident = None
    m = re.search(r"(?:youtube\.com/watch\?v=|youtu\.be/|youtube\.com/shorts/)([A-Za-z0-9_-]{6,})", url)
    if m:
        ident = m.group(1)
    title = html.escape(v.get("title") or ("%s on the channel" % record["name"]))
    # only the short label sits above the player: the player carries its own title and channel plate
    # at the top of the frame, so a second long title above it reads as a collision, especially on a
    # phone where the frame is the full width of the column. The episode title goes under the player.
    heading = ('  <p class="vidkick">%s%s</p>\n'
               % (label("The video"),
                  ' <span class="mono" dir="ltr" style="font-size:12px">scheduled</span>'
                  if status == "scheduled" else ""))
    caption = '  <p class="vidcap"><b>%s</b></p>\n' % title
    if not ident:
        return heading + ('  <div class="visit"><a class="visitbtn" href="%s" target="_blank" rel="noopener">'
                          'Watch %s <span class="arw" aria-hidden="true">&#8599;</span></a></div>\n'
                          % (html.escape(url, quote=True), title)) + caption
    # a Short is vertical, so its frame keeps that shape and the frame itself is as wide as the player
    vertical = "/shorts/" in url
    frame = ('  <div class="vidframe vertical">\n    <iframe src="https://www.youtube-nocookie.com/embed/%s" '
             'title="%s" loading="lazy" allow="accelerometer; clipboard-write; encrypted-media; '
             'picture-in-picture" allowfullscreen></iframe>\n  </div>\n'
             % (ident, title)) if vertical else (
             '  <div class="vidframe">\n    <iframe src="https://www.youtube-nocookie.com/embed/%s" '
             'title="%s" loading="lazy" allow="accelerometer; clipboard-write; encrypted-media; '
             'picture-in-picture" allowfullscreen></iframe>\n  </div>\n' % (ident, title))
    return heading + frame + caption


def outbound_block(record, guide):
    """The link to the tool itself; an affiliate link says so on the page."""
    o = record.get("outbound") or (guide or {}).get("outbound") or {}
    url = o.get("url") or record.get("official_url")
    if not url:
        return ""
    kind = (o.get("kind") or "official").lower()
    if kind == "affiliate":
        note = o.get("disclosure") or "This is an affiliate link: the site may earn a commission if you sign up through it, at no cost to you."
        # the button earns, and says so: it goes through the affiliate link, marked sponsored,
        # with the disclosure paragraph underneath it
        return ('  <div class="visit"><a class="visitbtn" href="%s" target="_blank" rel="noopener sponsored">'
                'Open %s <span class="arw" aria-hidden="true">&#8599;</span></a></div>\n'
                '  <p class="sect-sub" style="margin:10px 0 0">%s</p>\n'
                % (html.escape(url, quote=True), html.escape(record["name"]), html.escape(note)))
    return ""  # an official link is the page's own Open button; only an affiliate link is called out here



def inject_shot_figures(path, tool):
    """Put the page's captures into a page the build keeps as it is, because it is longer than
    the record would generate. Only our own shot figures are touched: any earlier one is
    replaced, so a re-run does not stack them."""
    record = tool["record"]
    guide = load_guide(record)
    extra = sidecar_shots(record)
    if extra:
        guide = dict(guide or {})
        guide["shots"] = (guide.get("shots") or []) + extra
    block = shots_block(guide, "summary")
    text = read(path)
    stripped = re.sub(r'\n? *<figure class="shot[^"]*">.*?</figure>', "", text, flags=re.S)
    if not block:
        if stripped == text:
            return False
        with open(path, "w", encoding="utf-8") as f:
            f.write(stripped)
        return True
    text = stripped
    at = -1
    i = text.find('<div class="answer">')
    if i >= 0:
        j = text.find("</p>", i)
        if j >= 0:
            at = text.find("</div>", j) + len("</div>")
    if at < 0:
        i = text.find('<section class="notes guide"')
        if i >= 0:
            j = text.find("</p>", i)
            if j >= 0:
                at = j + len("</p>")
    if at < 0:
        return False
    # a fixed seam on both sides: the block ends with its own newline and the page keeps
    # its blank line, so a second run replaces the same bytes instead of growing the gap
    text = text[:at] + "\n" + block.rstrip("\n") + "\n\n" + re.sub(r"\A\n+", "", text[at:])
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return True


def inject_blocks(path, sec, tool):
    """Put the guide, the video and the link onto a page the site already had."""
    record = tool["record"]
    guide = load_guide(record)
    meta = load_guide_meta(record)
    block = (guide_block(guide, record) + table_block(guide) + shots_block(guide, "table")
             + shots_block(guide, "end") + video_block(record, meta) + outbound_block(record, meta))
    text = read(path)
    if "<!--cat:blocks:start-->" in text:
        i = text.index("<!--cat:blocks:start-->") + len("<!--cat:blocks:start-->")
        j = text.index("<!--cat:blocks:end-->", i)
        text = text[:i] + ("\n" + block if block else "") + text[j:]
    elif not block:
        return False
    else:
        anchor = '<div class="visit">'
        if anchor not in text:
            return False
        i = text.index(anchor)
        text = text[:i] + "<!--cat:blocks:start-->\n" + block + "<!--cat:blocks:end-->\n  " + text[i:]
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return True


# ---------------------------------------------------------------------- main

def sweep(keep_sections, keep_tools):
    """Delete a page this script wrote that the data no longer has."""
    removed = []
    for path in sorted(os.listdir(TOOLDIR)):
        if not path.endswith(".html"):
            continue
        full = os.path.join(TOOLDIR, path)
        text = read(full)
        m = re.search(r"<!--section:([a-z0-9-]+)-->", text)
        if m and m.group(1) not in keep_sections:
            os.remove(full)
            removed.append(path)
            continue
        m = re.search(r"<!--generated:([a-z0-9-]+)-->", text)
        if m and m.group(1) not in keep_tools:
            os.remove(full)
            removed.append(path)
    return removed


MARK_IN_NAME = 'class="nm"><img'


CARD_TAG = re.compile(r'<a class="card[^"]*"(?=[^>]*data-name="([^"]+)")[^>]*data-tags="([^"]*)"[^>]*>')


def carry_tags(text, old):
    """Keep the data-tags a card already carries, because this render does not own them.

    tools_index.py writes the tags and runs after this file; a render on its own would otherwise
    blank every one of them, which is what happened when another agent's copy of this script was
    run. Tags on the old page are matched by the card's data-name and put back on the new one.
    """
    if not old:
        return text, 0
    kept = {name: tags for name, tags in CARD_TAG.findall(old) if tags.strip()}
    if not kept:
        return text, 0

    carried = [0]

    def fix(m):
        name, tags = m.group(1), m.group(2)
        if tags.strip() or name not in kept:
            return m.group(0)
        carried[0] += 1
        return m.group(0).replace('data-tags="%s"' % tags, 'data-tags="%s"' % kept[name], 1)

    return CARD_TAG.sub(fix, text), carried[0]


def write_tools(text):
    """Write tools.html only when the page keeps every mark beside a name, and every tag, that it has now.

    The card work lives in tools.html itself, so a render that would quietly drop it stops
    here instead of shipping: the file is left exactly as it was and the run says why.
    """
    try:
        old = read(TOOLS)
    except FileNotFoundError:
        old = ""
    if old.count(MARK_IN_NAME) > text.count(MARK_IN_NAME):
        raise SystemExit(
            "refusing to write %s: the generated page carries %d marks beside names, the file has %d. "
            "Nothing was written. Fix card_html/name_line_band before rendering again."
            % (TOOLS, text.count(MARK_IN_NAME), old.count(MARK_IN_NAME)))
    text, carried = carry_tags(text, old)
    lost = [name for name, tags in CARD_TAG.findall(old) if tags.strip()
            and not dict(CARD_TAG.findall(text)).get(name, "").strip()]
    if lost:
        raise SystemExit(
            "refusing to write %s: %d cards would lose their data-tags (%s). Nothing was written."
            % (TOOLS, len(lost), ", ".join(sorted(lost)[:6])))
    with open(TOOLS, "w", encoding="utf-8") as f:
        f.write(text)
    print("data-tags carried onto regenerated cards:", carried)


# ---------------------------------------------------------------- design system
# One stylesheet and one body class on every page, generated or hand-written, applied
# after the build has written its files so nothing can miss it.
V2_VER = 25
V2_LINK = '<link rel="stylesheet" href="%sassets/design-v2.css?v=' + str(V2_VER) + '">'
REVEAL_JS = """<script>
(function(){
  var els=document.querySelectorAll('main figure.shot,main .box,main section.guide>p,main .limits li,main .vidframe');
  if(!('IntersectionObserver' in window)||!els.length){return}
  var io=new IntersectionObserver(function(es){es.forEach(function(e){
    if(e.isIntersecting){e.target.classList.add('in');io.unobserve(e.target)}})},
    {rootMargin:'0px 0px -6% 0px',threshold:0.06});
  els.forEach(function(e,i){e.classList.add('reveal');
    e.style.transitionDelay=(Math.min(i,5)*45)+'ms';io.observe(e)});
})();
</script>"""

# The age of a read, worked out on the reader's own date: a page that says "recently checked" keeps
# saying it only while the date beside it is within the two weeks how-we-check.html defines.
FRESH_MARK = "querySelectorAll('.fresh[data-checked]')"
V2_JS = """<script>
(function(){
  var els=document.querySelectorAll('.fresh[data-checked]');
  if(!els.length){return}
  var now=new Date();
  var today=Date.UTC(now.getFullYear(),now.getMonth(),now.getDate());
  for(var i=0;i<els.length;i++){
    var p=(els[i].getAttribute('data-checked')||'').split('-');
    if(p.length!==3){continue}
    var days=Math.round((today-Date.UTC(+p[0],+p[1]-1,+p[2]))/86400000);
    els[i].textContent = days<=14 ? 'Recently checked' : (days<=30 ? 'Due for review' : 'May be outdated');
  }
})();
(function(){
  var els=document.querySelectorAll('.tnew[data-added]');
  if(!els.length){return}
  var now=new Date();
  var today=Date.UTC(now.getFullYear(),now.getMonth(),now.getDate());
  var M={January:0,February:1,March:2,April:3,May:4,June:5,July:6,August:7,September:8,October:9,November:10,December:11};
  for(var i=0;i<els.length;i++){
    var p=(els[i].getAttribute('data-added')||'').split(' ');
    if(p.length!==3||M[p[1]]===undefined){continue}
    var days=Math.round((today-Date.UTC(+p[2],M[p[1]],+p[0]))/86400000);
    if(days<=7){els[i].style.display=''}
  }
})();
(function(){
  var els=document.querySelectorAll('main figure.shot,main .box,main section.guide>p,main .limits li,main .vidframe');
  if(!('IntersectionObserver' in window)||!els.length){return}
  var io=new IntersectionObserver(function(es){es.forEach(function(e){
    if(e.isIntersecting){e.target.classList.add('in');io.unobserve(e.target)}})},
    {rootMargin:'0px 0px -6% 0px',threshold:0.06});
  els.forEach(function(e,i){e.classList.add('reveal');
    e.style.transitionDelay=(Math.min(i,5)*45)+'ms';io.observe(e)});
})();
</script>"""


def v2ify(path):
    """Put the design system on one page: the body class, the stylesheet, the reveal."""
    text = read(path)
    # a page built before the freshness check carries only the reveal: upgrade the script in place
    if FRESH_MARK not in text and REVEAL_JS in text:
        text = text.replace(REVEAL_JS, V2_JS, 1)
    # a page in tools/ that links the footer's "How we check" must climb out of the folder
    if os.path.basename(os.path.dirname(path)) == os.path.basename(TOOLDIR):
        text = text.replace('href="index.html#how"', 'href="../index.html#how"')
    # keep one stylesheet link per page and keep its version current
    stamped = re.sub(r"design-v2\.css\?v=\d+", "design-v2.css?v=%d" % V2_VER, text)
    kept, seen = [], False
    for ln in stamped.split("\n"):
        if "design-v2.css" in ln:
            if seen:
                continue
            seen = True
        kept.append(ln)
    stamped = "\n".join(kept)
    if stamped != text:
        with open(path, "w", encoding="utf-8") as f:
            f.write(stamped)
        text = stamped
    if "design-v2.css" in text and re.search(r'class="[^"]*\bv2\b', text):
        return False
    m = re.search(r"<body([^>]*)>", text)
    if not m or "</head>" not in text:
        return False
    attrs = m.group(1)
    if 'class="' in attrs:
        attrs = re.sub(r'class="([^"]*)"', lambda mm: 'class="%s v2"' % mm.group(1).strip(), attrs, count=1)
    else:
        attrs = attrs + ' class="v2"'
    text = text[:m.start()] + "<body%s>" % attrs + text[m.end():]
    prefix = "" if os.path.dirname(os.path.abspath(path)) == ROOT else "../"
    # a page generated from tools.html already carries the link: adding a second one
    # made every build a 94-file diff of duplicate stylesheet lines
    if "design-v2.css" not in text:
        text = text.replace("</head>", (V2_LINK % prefix) + "\n</head>", 1)
    text = text.replace("</body>", V2_JS + "\n</body>", 1)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return True


def pband_all():
    """Wrap the crumbs + toolhead block that opens a tool page in <div class="pband">,
    so every page opens with the same band-and-line structure as the home page."""
    import glob
    changed = 0
    for path in glob.glob(os.path.join(ROOT, "*.html")) + glob.glob(os.path.join(TOOLDIR, "*.html")):
        try:
            with open(path, encoding="utf-8") as f:
                s = f.read()
        except OSError:
            continue
        if 'class="pband"' in s:
            continue
        i = s.find('<div class="crumbs')
        if i < 0:
            continue
        j = s.find('<div class="toolhead">', i)
        if j < 0:
            continue
        k = j + len('<div class="toolhead">')
        depth = 1
        while depth > 0:
            nd = s.find('<div', k)
            nc = s.find('</div>', k)
            if nc < 0:
                break
            if 0 <= nd < nc:
                depth += 1
                k = nd + 4
            else:
                depth -= 1
                k = nc + 6
        if depth != 0:
            continue
        s = s[:i] + '<div class="pband">' + s[i:k] + '</div>' + s[k:]
        with open(path, "w", encoding="utf-8") as f:
            f.write(s)
        changed += 1
    return changed


def v2ify_all():
    n = 0
    for folder in (ROOT, TOOLDIR):
        for name in sorted(os.listdir(folder)):
            if name.endswith(".html"):
                n += 1 if v2ify(os.path.join(folder, name)) else 0
    return n


def main():
    src = read(TOOLS)
    tools_page = render_tools(src)
    write_tools(tools_page)

    written, generated, injected, kept_hand, kept_long, held_date, shot_pages = [], [], [], [], [], [], []
    for sec in SECTIONS:
        out = os.path.join(TOOLDIR, sec["file"] + ".html")
        with open(out, "w", encoding="utf-8") as f:
            f.write(section_page(src, sec))
        written.append(sec["file"])
        for t in sec["tools"]:
            if t["record"] is None:
                continue
            path = os.path.join(TOOLDIR, t["slug"] + ".html")
            short = bool(load_guide(t["record"]))
            if t["slug"] in HAND_PAGES and os.path.exists(path):
                kept_hand.append(t["slug"])
                continue
            if t["record"].get("existing_page") and os.path.exists(path) and not short:
                if inject_blocks(path, sec, t):
                    injected.append(t["slug"])
                continue
            text = short_video_page(src, sec, t) if short else tool_page(src, sec, t)
            # a page carrying a later read date than the catalogue is either a real re-read the
            # catalogue has not caught up with, or a mistake: either way it is not ours to overwrite
            if os.path.exists(path):
                old_text = read(path)
                old_date, new_date = page_read_date(old_text), (t["record"].get("free_plan") or {}).get("read_date")
                if old_date and new_date and old_date > new_date:
                    held_date.append((t["slug"], old_date, new_date))
                    continue
            # a page longer than the one this record would produce is somebody else's work: keep it and
            # say so, rather than quietly replacing it with a thinner page
            if os.path.exists(path):
                # the length that matters is the page's own, not a schema block riding in its head:
                # the directory ItemList used to sit on every tool page and made each one look 11 KB
                # longer than the page it holds, so it is measured out of both sides here
                old_len = len(no_ldjson(no_design_js(read(path))))
                if old_len > len(no_ldjson(no_design_js(text))) * 1.10:
                    kept_long.append((t["slug"], old_len, len(text)))
                    if inject_shot_figures(path, t):
                        shot_pages.append(t["slug"])
                    continue
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            generated.append(t["slug"])

    keep_tools = {t["slug"] for s in SECTIONS for t in s["tools"]} | CLOSED_SLUGS
    removed = sweep(set(written), keep_tools)

    # a closed tool keeps a page but is in no list: its page says so, with no free-plan claim
    for r in CLOSED:
        sec = next((s for s in SECTIONS if s["id"] == r["section"]), None)
        if sec is None:
            continue
        path = os.path.join(TOOLDIR, r["slug"] + ".html")
        with open(path, "w", encoding="utf-8") as f:
            f.write(closed_tool_page(src, sec, {"slug": r["slug"], "name": r["name"], "record": r, "card": None}))
        generated.append(r["slug"] + " (closed)")

    # the tool count on the home page folder row counts the tools the site lists
    total = len({t["slug"] for s in SECTIONS for t in s["tools"]})
    index = read(INDEX)
    index = re.sub(r'(<span class="fcnt mono">)\d+ tools(</span>)', r'\g<1>%d tools\2' % total, index)
    index = re.sub(r'(<span class="tdate mono">)\d+ tools(</span>)', r'\g<1>%d tools\2' % total, index)
    index = re.sub(r'(<b>)\d+(</b> AI Tools)', r'\g<1>%d\g<2>' % total, index)
    index = re.sub(r'\d+ tool pages, last re-checked between', '%d tool pages, last re-checked between' % total, index)
    # the date range in that sentence follows the catalogue's own read dates
    ds = sorted({t["record"]["free_plan"]["read_date"] for s in SECTIONS for t in s["tools"]
                 if t["record"] and t["record"]["free_plan"].get("read_date")})
    if ds:
        lo, hi = long_date(ds[0]), long_date(ds[-1])
        claim = ("All %d tool pages were last re-checked on %s." % (total, lo) if lo == hi else
                 "%d tool pages, last re-checked between %s and %s." % (total, lo, hi))
        index = re.sub(r'<p class="foldnote">[^<]*</p>', '<p class="foldnote">%s</p>' % claim, index, count=1)
    with open(INDEX, "w", encoding="utf-8") as f:
        f.write(index)

    print("sections:", len(SECTIONS), "tools:", total)
    print("section pages:", ", ".join(written))
    print("captures placed on kept pages:", ", ".join(shot_pages) or "none")
    print("tool pages generated:", ", ".join(generated) or "none")
    print("blocks injected into existing pages:", ", ".join(injected) or "none")
    print("hand pages kept:", ", ".join(kept_hand) or "none")
    print("longer existing pages kept:", ", ".join("%s (%d kept vs %d generated)" % k for k in kept_long) or "none")
    print("held for a date conflict (page vs catalogue):",
          ", ".join("%s (page %s, catalogue %s)" % k for k in held_date) or "none")
    print("removed:", ", ".join(removed) or "none")
    print("page bands applied to %d page(s)" % pband_all())
    print("design system applied to %d page(s)" % v2ify_all())


if __name__ == "__main__":
    main()
