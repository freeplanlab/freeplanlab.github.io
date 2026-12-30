#!/usr/bin/env python3
"""The site's sections, read from data.

Two data files feed it:
    data/catalogue.json      the tools catalogue another agent maintains: sections, tools,
                             each tool's verified free plan, commercial use and links.
    _data/site-sections.json the sections the site already had before the catalogue reached
                             them, so the tools on those pages keep their home until the
                             catalogue covers them.

The site's own cards on tools.html say which section each tool the site already has belongs
to. A card that is not in the catalogue stays where it is; a catalogue tool joins the section
the catalogue gives it. A section with no tools is dropped, so an empty section can never be
rendered.

Exports
    SECTIONS   sections in site order: id, title, label, blurb, file, tools
    KIND       tool slug -> section id
    KINDFILE   section id -> page file under tools/
    KINDLABEL  section id -> HTML-escaped section title
    KINDORDER  section ids in site order
"""
import html
import json
import os
import re
import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CATALOGUE = os.path.join(ROOT, "data", "catalogue.json")
SITE_SECTIONS = os.path.join(ROOT, "_data", "site-sections.json")
TOOLS_PAGE = os.path.join(ROOT, "tools.html")

# The kind an older site card carries -> the catalogue section that now holds that work.
KIND_TO_SECTION = {
    "video": "video",
    "image": "image",
    "research": "search",
    "coding": "coding",
    "assistants": "assistants",
    "voice": "voice",
    "music": "music",
}

CARD_RE = re.compile(r'  <a class="card[^"]*"[^>]*?href="tools/([a-z0-9-]+)\.html">.*?\n  </a>\n', re.S)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def long_date(iso):
    """2026-12-17 -> 17 December 2026."""
    d = datetime.date.fromisoformat(iso)
    return "%d %s %d" % (d.day, d.strftime("%B"), d.year)


def site_cards(html_text):
    out = {}
    for m in CARD_RE.finditer(html_text):
        block = m.group(0)
        if 'data-src="cat"' in block:
            continue  # a card this site's renderer wrote; it is rebuilt from the record every run
        kind = re.search(r'data-kind="([^"]*)"', block)
        name = re.search(r'<div class="nm">([^<]*)', block)
        out[m.group(1)] = {
            "card": block,
            "kind": kind.group(1) if kind else "",
            "name": html.unescape(name.group(1)).strip() if name else m.group(1),
        }
    return out


def build():
    cat = json.loads(read(CATALOGUE))
    extra = json.loads(read(SITE_SECTIONS))["sections"] if os.path.exists(SITE_SECTIONS) else []
    cards = site_cards(read(TOOLS_PAGE))

    sections, by_id = [], {}

    def add(sec):
        sections.append(sec)
        by_id[sec["id"]] = sec

    for s in cat["sections"]:
        add({"id": s["id"], "title": s["title"], "blurb": s["blurb"], "file": s["id"], "tools": []})

    def site_section(kind):
        """The section a site card belongs to, created from site data when the catalogue has none."""
        if kind in by_id:
            return by_id[kind]
        meta = next((x for x in extra if x["id"] == kind), None)
        if meta is None:
            return None
        add({"id": kind, "title": meta["title"], "blurb": meta["blurb"], "file": kind, "tools": []})
        return by_id[kind]

    # catalogue tools, in the catalogue's own order. A tool marked listed:false (a service
    # that has closed) keeps its own page but joins no section, so no card, no section list
    # and no count ever includes it.
    for t in cat["tools"]:
        if t.get("listed") is False:
            CLOSED.append(t)
            continue
        sec = by_id.get(t["section"])
        if sec is None:
            raise SystemExit("catalogue: %s sits in section %s, which the catalogue does not define" % (t["slug"], t["section"]))
        sec["tools"].append({"slug": t["slug"], "name": t["name"], "record": t, "card": None})

    # Every card is written from the catalogue record, so a card can never carry a fact the
    # catalogue does not hold. A card on the page that the catalogue does not know is an error.
    stray = sorted(set(cards) - {t["slug"] for t in cat["tools"]})
    if stray:
        raise SystemExit("tools.html has cards the catalogue does not: " + ", ".join(stray))

    return [s for s in sections if s["tools"]]


CLOSED = []
SECTIONS = build()
CLOSED_SLUGS = {t["slug"] for t in CLOSED}
KIND = {}
KINDFILE = {}
KINDLABEL = {}
KINDORDER = []
for _s in SECTIONS:
    KINDORDER.append(_s["id"])
    KINDFILE[_s["id"]] = _s["file"]
    KINDLABEL[_s["id"]] = html.escape(_s["title"], quote=False)
    _s["label"] = html.escape(_s["title"], quote=False)
    for _t in _s["tools"]:
        if _t["slug"] in KIND:
            raise SystemExit("catalogue: %s is listed in two sections (%s and %s)" % (_t["slug"], KIND[_t["slug"]], _s["id"]))
        KIND[_t["slug"]] = _s["id"]


def tools():
    return [t for s in SECTIONS for t in s["tools"]]


def check(card_slugs):
    """Problems between the model and the page. Empty means the render can go ahead."""
    problems = []
    known = set(card_slugs)
    for s in SECTIONS:
        if not s["tools"]:
            problems.append("section %s has no tools" % s["id"])
    for slug in sorted(known - set(KIND)):
        problems.append("%s has a card but no section" % slug)
    for slug in sorted(set(KIND) - known):
        problems.append("%s is in a section but has no card on tools.html" % slug)
    files = [s["file"] for s in SECTIONS]
    for f in set(files):
        if files.count(f) > 1:
            problems.append("two sections share the page file %s.html" % f)
    return problems


if __name__ == "__main__":
    for s in SECTIONS:
        print("%-14s %-26s %2d  %s.html" % (s["id"], s["title"], len(s["tools"]), s["file"]))
    print("%d sections, %d tools" % (len(SECTIONS), len(KIND)))
