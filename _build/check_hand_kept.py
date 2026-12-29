#!/usr/bin/env python3
"""Check the hand-kept tool pages against their catalogue records.

The build skips these pages, so a record change does not reach them. This check compares what the
record says with what the page prints:

  * the record's free-plan read date must appear on the page, in the page's long form;
  * the record's commercial note, when there is one, should appear on the page; a note that is not
    there is reported as a warning, because some pages deliberately state the limit in their own
    words (Synthesia's ad restriction is the case that matters).

Exit 1 when a date is missing from its page, 0 otherwise.
"""
import html
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = ["runway", "murf", "lovable", "grammarly", "veed", "flux", "synthesia"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]


def long_date(iso):
    y, m, d = (int(x) for x in iso.split("-"))
    return "%d %s %d" % (d, MONTHS[m - 1], y)


def plain(text):
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", html.unescape(text))


def main():
    cat = json.load(open(os.path.join(ROOT, "data", "catalogue.json"), encoding="utf-8"))
    records = {t["slug"]: t for t in cat["tools"]}
    bad, warned = [], []
    for slug in PAGES:
        rec = records[slug]
        path = os.path.join(ROOT, "tools", slug + ".html")
        if not os.path.exists(path):
            bad.append((slug, "page missing"))
            continue
        text = plain(open(path, encoding="utf-8").read())
        iso = (rec.get("free_plan") or {}).get("read_date")
        if iso:
            want = long_date(iso)
            if want not in text:
                bad.append((slug, "page does not carry the record's read date %s" % want))
        note = ((rec.get("commercial_use") or {}).get("note") or "").strip()
        # the commercial note carries its own read date; the page states the position in its own
        # words, so the date is what tells you whether the page has caught up with the record
        for iso_note in sorted(set(re.findall(r"\d{4}-\d{2}-\d{2}", note))):
            want = long_date(iso_note)
            if want not in text:
                warned.append((slug, "commercial note is read %s, the page does not carry that date" % want))
    # compare.html is one card per comparison in the pairing map (data/comparisons.json), generated
    # from that map plus the records. It fails if a comparison loses its card, if the grid of
    # per-tool plan cards creeps back onto the page (it belongs on tools.html), if a pairing names a
    # slug the catalogue does not have, or if a link from the home page lands nowhere.
    cmp_path = os.path.join(ROOT, "compare.html")
    data_path = os.path.join(ROOT, "data", "comparisons.json")
    if os.path.exists(cmp_path) and os.path.exists(data_path):
        cmp_text = open(cmp_path, encoding="utf-8").read()
        if 'id="plan-' in cmp_text:
            bad.append(("compare.html", "carries per-tool plan cards again; that grid belongs on tools.html"))
        data = json.load(open(data_path, encoding="utf-8"))
        known = {t.get("slug") for t in cat["tools"]}
        entries = data.get("comparisons") or []
        for entry in entries:
            for slug in entry.get("tools") or []:
                if slug not in known:
                    bad.append(("data/comparisons.json", "%s names a slug the catalogue does not have: %s"
                                % (entry.get("slug"), slug)))
        want = [e for e in entries if all(t in known for t in e.get("tools") or [])]
        cards = len(re.findall(r'<div class="card[^"]*" id="[\w-]+">', cmp_text))
        if cards != len(want):
            bad.append(("compare.html", "%d comparison cards against %d pairings in data/comparisons.json"
                        % (cards, len(want))))
        for entry in want:
            if 'id="%s"' % entry.get("slug") not in cmp_text:
                bad.append(("compare.html", "no card for the comparison %s" % entry.get("slug")))
        # every tool with a counterpart has to appear on the page: that is the whole point of the map
        used = {t for entry in want for t in entry.get("tools") or []}
        unpaired = set((data.get("no_counterpart") or []))
        for slug in sorted(known - used - unpaired):
            bad.append(("data/comparisons.json", "%s has no comparison and is not listed as having no counterpart" % slug))
        home_path = os.path.join(ROOT, "index.html")
        if os.path.exists(home_path):
            home = open(home_path, encoding="utf-8").read()
            for anchor in sorted(set(re.findall(r'compare\.html#([\w-]+)', home))):
                if 'id="%s"' % anchor not in cmp_text:
                    bad.append(("compare.html", "the home page links to #%s, which lands nowhere" % anchor))
        # every comparison has its own page, and the tool pages link straight to it
        for entry in want:
            page = "-vs-".join(entry["tools"])
            page_path = os.path.join(ROOT, "compare", page + ".html")
            if not os.path.exists(page_path):
                bad.append(("compare/%s.html" % page, "the comparison page was never written"))
                continue
            for slug in entry.get("tools") or []:
                tool_path = os.path.join(ROOT, "tools", slug + ".html")
                if os.path.exists(tool_path):
                    if "compare/%s.html" % page not in open(tool_path, encoding="utf-8").read():
                        bad.append(("tools/%s.html" % slug,
                                    "does not link its comparison page compare/%s.html" % page))

    for slug, why in bad:
        print("FAIL %s: %s" % (slug, why))
    for slug, why in warned:
        print("warn %s: %s" % (slug, why))
    print("%d hand-kept tool pages and compare.html checked, %d failures, %d commercial warnings"
          % (len(PAGES), len(bad), len(warned)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
