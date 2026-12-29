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
    # compare.html is generated from the records now: its card count and its stamp have to agree with
    # the catalogue, or it has gone stale the way it did when it was hand-written
    cmp_path = os.path.join(ROOT, "compare.html")
    if os.path.exists(cmp_path):
        cmp_text = open(cmp_path, encoding="utf-8").read()
        cards = len(re.findall(r'<a id="[\w-]+" class="card', cmp_text))
        verified = [t for t in cat["tools"] if (t.get("free_plan") or {}).get("status") == "verified"]
        if cards != len(verified):
            bad.append(("compare.html", "%d cards against %d verified records" % (cards, len(verified))))
        dates = sorted((t.get("free_plan") or {}).get("read_date") for t in verified
                       if (t.get("free_plan") or {}).get("read_date"))
        if dates:
            stamp = long_date(dates[-1])
            if stamp not in cmp_text:
                bad.append(("compare.html", "stamp does not carry the newest read date %s" % stamp))
        # the head-to-head cards are the comparisons the site leads with: each pair needs its card,
        # and the home page's links must land on one of them
        pairs_path = os.path.join(ROOT, "data", "comparisons.json")
        if os.path.exists(pairs_path):
            pairs = json.load(open(pairs_path, encoding="utf-8")).get("pairs") or []
            for pair in pairs:
                if 'id="%s"' % pair.get("a") not in cmp_text:
                    bad.append(("compare.html", "no head-to-head card for %s vs %s"
                                % (pair.get("a"), pair.get("b"))))
        home_path = os.path.join(ROOT, "index.html")
        if os.path.exists(home_path):
            home = open(home_path, encoding="utf-8").read()
            for anchor in sorted(set(re.findall(r'compare\.html#([\w-]+)', home))):
                if 'id="%s"' % anchor not in cmp_text:
                    bad.append(("compare.html", "the home page links to #%s, which lands nowhere" % anchor))

    for slug, why in bad:
        print("FAIL %s: %s" % (slug, why))
    for slug, why in warned:
        print("warn %s: %s" % (slug, why))
    print("%d hand-kept tool pages and compare.html checked, %d failures, %d commercial warnings"
          % (len(PAGES), len(bad), len(warned)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
