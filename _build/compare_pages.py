#!/usr/bin/env python3
"""Write one page per comparison: compare/<a>-vs-<b>.html.

Each page carries the comparison the site already stands behind on compare.html, in full: both
records with the free line the vendor states and the day we read it, the commercial position, the
"better for what" line and the verdict computed by compare_page.py from the records' own fields,
and the two tool pages linked. The card on compare.html opens it.

  python3 _build/compare_pages.py
"""
import html
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render  # noqa: E402
import compare_page as cp  # noqa: E402

ROOT = render.ROOT
OUT = os.path.join(ROOT, "compare")
DATA = os.path.join(ROOT, "data", "comparisons.json")
BASE = "https://freeplanlab.github.io/"


def page_slug(entry):
    return "-vs-".join(entry["tools"])


# What a search result shows before it cuts the line: a title past this loses its last words, and a
# description past it loses its last sentence. Both are written to fit, not truncated afterwards.
TITLE_BUDGET = 65
DESC_BUDGET = 158
BRAND = len(" | FreePlan Lab")


def title_of(names):
    """The page's title. The question is the better title while it fits; when the tool names are too
    long for it, the pair and what the page holds carry it instead, and the brand suffix gives way."""
    if len(names) == 2:
        question = "Is %s better than %s for free?" % (names[0], names[1])
        if len(question) + BRAND <= TITLE_BUDGET:
            return question
    return "%s: free plans" % " vs ".join(names)


# Words that must not end a cut phrase: a sentence that stops on one of these reads as broken, and a
# search result that reads as broken is worse than one that says less.
DANGLING = {"a", "an", "the", "for", "on", "with", "to", "of", "and", "or", "at", "in", "as", "by",
            "from", "that", "this", "is", "are", "was", "were", "it", "its", "no", "not", "up", "per",
            "but", "than", "into", "over", "under", "about", "which", "while", "when", "if", "so"}


def clean_prefix(text, limit):
    """A claim cut to a whole phrase: at a comma when there is one, otherwise at a word, never leaving
    a word that cannot end a phrase. Returns "" when no clean cut exists inside the limit."""
    text = text.strip().rstrip(".,;:")
    if len(text) <= limit:
        return text
    cut = text[:limit]
    phrase = ""
    for sep in (", ", "; "):
        i = cut.rfind(sep)
        if i >= 18:
            phrase = cut[:i]
            break
    if not phrase:
        phrase = cut.rsplit(" ", 1)[0]
    words = phrase.split()
    while words and (words[-1].lower().strip(".,;:") in DANGLING or words[-1].endswith("'s")):
        words.pop()
    phrase = " ".join(words).rstrip(".,;:")
    return phrase if len(phrase) >= 18 else ""


def claim_of(r):
    """The claim the snippet carries for this tool, and whether it may be shortened.

    A page with no verified free plan says so in the site's own words: repeating a status label into a
    sentence reads as machine output, and shortening that phrase would break it."""
    fp = r.get("free_plan") or {}
    status = fp.get("status")
    if status == "unverified":
        return "no free-plan claim we could verify", True
    if status == "free_no_ai":
        return "no free AI on the free plan", True
    if status == "none_listed":
        return (fp.get("label") or "no free plan listed").lower(), True
    if status == "closed":
        return "the tool has closed", True
    line = re.sub(r"^Free: ", "", render.free_line(r)).strip().rstrip(".")
    return re.split(r"; |\. ", line)[0].strip().rstrip("."), False


def desc_of(recs, names):
    """The snippet: what each vendor publishes and the day we read it, in a sentence that fits.

    The old description pasted both records' whole free lines and stopped dead at 300 characters, so
    the result showed a sentence cut mid-word. This keeps one claim per tool and the read date that
    makes the claim checkable, shortens a claim only at a phrase boundary, and gives way to a plain
    summary rather than mangle it."""
    days = sorted(d for d in ((r.get("free_plan") or {}).get("read_date") for r in recs) if d)
    joined = " vs ".join(names)
    if len(recs) > 2:
        span = (cp.long_date(days[0]) if len(set(days)) == 1 else
                ("%s to %s" % (cp.long_date(days[0]), cp.long_date(days[-1]))) if len(days) > 1 else "")
        return ("%s free plans compared on the limits each vendor publishes%s."
                % (joined, (", read " + span) if span else ""))
    claims = [claim_of(r) for r in recs]
    if len(set(claims)) == 1 and claims[0][1]:
        when = cp.long_date(days[0]) if len(set(days)) == 1 else (
            "%s to %s" % (cp.long_date(days[0]), cp.long_date(days[-1])) if len(days) > 1 else "")
        said = {"no free-plan claim we could verify": "neither vendor publishes a free-plan figure",
                "no free plan listed": "neither lists a free plan"}.get(
                    claims[0][0], "both sides " + claims[0][0])
        return "%s: %s%s." % (joined, said, (", read " + when) if when else "")
    head = "%s on free: " % joined
    for cap in (72, 58, 44):
        parts = []
        for (claim, fixed), r in zip(claims, recs):
            text = claim if fixed else (clean_prefix(claim, cap) or "")
            if not text:
                break
            d = (r.get("free_plan") or {}).get("read_date")
            parts.append("%s (read %s)" % (text, cp.long_date(d)) if d else text)
        if len(parts) == len(recs):
            sentence = head + " against ".join(parts) + "."
            if len(sentence) <= DESC_BUDGET:
                return sentence
    when = ("%s and %s" % (cp.long_date(days[0]), cp.long_date(days[-1]))) if len(days) > 1 else (
        cp.long_date(days[0]) if days else "")
    # both claims, one date phrase: shorter than a date after each claim, so the numbers survive
    for cap in (72, 58, 44):
        parts = []
        for claim, fixed in claims:
            text = claim if fixed else (clean_prefix(claim, cap) or "")
            if not text:
                break
            parts.append(text)
        if len(parts) == len(claims):
            sentence = head + " against ".join(parts) + ((", read " + when) if when else "") + "."
            if len(sentence) <= DESC_BUDGET:
                return sentence
    # no clean way to carry both claims: say what the page holds and when it was read
    return ("%s free plans compared: what each vendor publishes%s."
            % (joined, (", read " + when) if when else ""))


def mark_html(r):
    """The tool's own mark, as the compare cards already carry it, in a plate so it reads on dark."""
    m = render.MARKS.get(r["slug"]) or {}
    f = m.get("file") or ""
    if not f:
        return ""
    if m.get("kind") == "word":
        return ('<img class="comp-word" src="../assets/%s" alt="%s">'
                % (html.escape(f, quote=True), html.escape(r["name"], quote=True)))
    return ('<span class="comp-plate"><img src="../assets/%s" alt="%s"></span>'
            % (html.escape(f, quote=True), html.escape(r["name"], quote=True)))


def row(r):
    fp = r.get("free_plan") or {}
    iso = fp.get("read_date")
    cu = (r.get("commercial_use") or {}).get("status") or "unverified"
    # a tool with no free plan cannot allow anything "on free": the claim is scoped to what exists
    onfree = " on free" if cp.has_free_plan(r) else ""
    cu_text = {"allowed": "Commercial use allowed%s, as the vendor states it." % onfree,
               "not_allowed": "Commercial use not allowed%s, as the vendor states it." % onfree,
               "not_stated": "The page we read does not say whether you may sell the output.",
               "unverified": "Commercial use not checked yet."}.get(cu, "")
    fresh = render.freshness(iso) if iso else ""
    return (
        '  <div class="box comp-box">\n'
        '    <div class="comp-h">\n'
        '      <h2><a href="../tools/%s.html">%s</a></h2>\n'
        '      %s\n'
        '    </div>\n'
        '    <p><b>%s</b></p>\n'
        '    <p>%s</p>\n'
        '    <p class="src mono">Read on the vendor&rsquo;s own page%s%s.</p>\n'
        '    <p>%s</p>\n'
        '    <p class="sect-sub"><a href="../tools/%s.html">Is %s free? The whole record &rarr;</a></p>\n'
        '  </div>\n'
        % (r["slug"], html.escape(r["name"]), mark_html(r), html.escape(render.free_line(r)), html.escape(cu_text),
           (": " + html.escape(fp.get("source_url") or "")) if fp.get("source_url") else "",
           (", " + cp.long_date(iso)) if iso else "",
           (" &middot; " + fresh) if fresh else "",
           r["slug"], html.escape(r["name"])))


def video_block(entry):
    """The comparison episode, played on the page under the blocks. No redirect link."""
    v = entry.get("video") or {}
    if not v:
        return ""
    if v.get("live"):
        title = html.escape(v.get("title") or "The comparison")
        return ('  <div class="box video-block">\n'
                '    <h2>%s</h2>\n'
                '    <p class="src mono">The episode, %s</p>\n'
                '    <div class="vidframe"><iframe src="https://www.youtube-nocookie.com/embed/%s" loading="lazy"\n'
                '      title="%s" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"\n'
                '      referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe></div>\n'
                '  </div>\n'
                % (title, cp.long_date(v["date"]), html.escape(v["id"], quote=True), title))
    # a scheduled date comes from data/upcoming.json, which follows Studio, so this page cannot
    # promise a day the channel has moved the episode off
    iso = cp.SCHEDULED.get(v.get("id")) or v["date"]
    return ('  <p class="sect-sub">The episode for this comparison goes live on %s.</p>\n'
            % cp.long_date(iso))


def page(src, entry, records):
    slugs = entry["tools"]
    recs = [records[s] for s in slugs]
    names = [r["name"] for r in recs]
    slug = page_slug(entry)
    header = render.chrome(src, '<header class="site">', "</header>")
    footer = render.chrome(src, '<footer class="site">', "</footer>")
    title = title_of(names)
    desc = desc_of(recs, names)
    # the brand goes on the title while the title still fits with it
    brand = len(title) + BRAND <= TITLE_BUDGET
    ld = render.ld_breadcrumbs([
        ("FreePlan Lab", BASE),
        ("Compare", BASE + "compare.html"),
        (" vs ".join(names), BASE + "compare/" + slug + ".html"),
    ])
    h1 = ("Is %s better than %s for free?" % (names[0], names[1]) if len(names) == 2
          else "%s: which free plan goes further?" % " vs ".join(names))
    h = render.head(src, "../../x", title, desc, brand=brand)
    # head() assumes a tool page: this page's own URL is the comparison's, not compare.html's
    h = h.replace('<link rel="canonical" href="https://freeplanlab.github.io/compare.html">',
                  '<link rel="canonical" href="%scompare/%s.html">' % (BASE, slug))
    h = h.replace('<meta property="og:url" content="https://freeplanlab.github.io/compare.html">',
                  '<meta property="og:url" content="%scompare/%s.html">' % (BASE, slug))
    return (
        h.replace("</head>", ld + "</head>")
        + "\n<body>\n" + header + """
<main>
<div class="wrap">
  <div class="crumbs mono"><a href="../index.html">FreePlan Lab</a> / <a href="../compare.html">Compare</a> / %(names)s</div>
  <div class="toolhead">
    <div class="mono amber">Head to head</div>
    <h1>%(h1)s</h1>
    <p class="sf">%(names)s, on the free plan each company publishes.</p>
  </div>
  <div class="answer">
    <div class="lbl mono">Better for what, on the record</div>
    <p>%(verdict)s</p>
  </div>
  <div class="cols">
%(rows)s  </div>
%(video)s  <p class="sect-sub" style="margin:26px 0 0"><a href="../compare.html">Every comparison &rarr;</a> &nbsp;&middot;&nbsp; <a href="../tools.html">Every tool, by section &rarr;</a></p>
</div>
</main>
""" % {"names": html.escape(" vs ".join(names)), "h1": html.escape(h1),
       "verdict": html.escape(cp.verdict(recs, entry.get("section"))),
       "rows": "".join(row(r) for r in recs),
       "video": video_block(entry)}
        + footer + "\n</body>\n</html>\n"
    )


def main():
    src = open(os.path.join(ROOT, "compare.html"), encoding="utf-8").read()
    data = json.load(open(DATA, encoding="utf-8"))
    cp.SCHEDULED = cp.scheduled_dates()
    records = cp.records_by_slug()
    os.makedirs(OUT, exist_ok=True)
    entries = [c for c in data.get("comparisons") or [] if all(t in records for t in c["tools"])]
    written = []
    for entry in entries:
        slug = page_slug(entry)
        text = page(src, entry, records)
        open(os.path.join(OUT, slug + ".html"), "w", encoding="utf-8").write(text)
        written.append(slug)
    keep = set(written)
    for name in sorted(os.listdir(OUT)):
        if name.endswith(".html") and name[:-5] not in keep:
            os.remove(os.path.join(OUT, name))
    # the design system, exactly as the tool pages get it from render.py
    for name in sorted(os.listdir(OUT)):
        if name.endswith(".html"):
            render.v2ify(os.path.join(OUT, name))
    print("comparison pages:", len(written))


if __name__ == "__main__":
    main()
