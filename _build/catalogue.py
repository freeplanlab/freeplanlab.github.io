#!/usr/bin/env python3
"""The section structure, read from _data/catalogue.json.

One place decides which sections the site has, what each is called, which page
file carries it and which tools sit in it. Every builder imports from here, so
adding a section, renaming one or moving a tool is a data edit plus a re-run,
never a change to the generators.

Exports
    SECTIONS   list of dicts, in site order: key, label, label_plain, file, blurb, tools
    KIND       slug -> section key
    KINDFILE   section key -> page file under tools/
    KINDLABEL  section key -> HTML-escaped label
    KINDORDER  the section keys, in site order
    check(known)  validation against the tools the site actually has
"""
import html
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PATH = os.path.join(ROOT, "_data", "catalogue.json")


def load(path=PATH):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


_DATA = load()

SECTIONS = []
KIND = {}
KINDFILE = {}
KINDLABEL = {}
KINDORDER = []

for _s in _DATA["sections"]:
    _plain = _s["label"]
    SECTIONS.append({
        "key": _s["key"],
        "label": html.escape(_plain, quote=False),
        "label_plain": _plain,
        "file": _s.get("file") or _s["key"],
        "title": _s.get("title") or (_plain + " tools"),
        "blurb": _s["blurb"],
        "tools": list(_s["tools"]),
    })
    KINDORDER.append(_s["key"])
    KINDFILE[_s["key"]] = _s.get("file") or _s["key"]
    KINDLABEL[_s["key"]] = html.escape(_plain, quote=False)
    for _t in _s["tools"]:
        if _t in KIND:
            raise SystemExit("catalogue: %s is in two sections (%s and %s)" % (_t, KIND[_t], _s["key"]))
        KIND[_t] = _s["key"]


def check(known):
    """Return a list of problems; empty means the catalogue is sound.

    known: the tool slugs the site actually has pages and cards for.
    """
    problems = []
    known = set(known)
    for s in SECTIONS:
        if not s["tools"]:
            problems.append("section %s has no tools" % s["key"])
        for t in s["tools"]:
            if t not in known:
                problems.append("section %s lists %s, which the site has no card for" % (s["key"], t))
    for t in sorted(known - set(KIND)):
        problems.append("%s has a card but no section" % t)
    files = [s["file"] for s in SECTIONS]
    for f in set(files):
        if files.count(f) > 1:
            problems.append("two sections share the page file %s.html" % f)
    return problems


if __name__ == "__main__":
    for s in SECTIONS:
        print("%-14s %-24s %2d  %s" % (s["key"], s["label_plain"], len(s["tools"]), s["file"]))
    print("%d sections, %d tools" % (len(SECTIONS), len(KIND)))
