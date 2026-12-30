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


def title_of(names):
    if len(names) == 2:
        return "Is %s better than %s for free?" % (names[0], names[1])
    return "%s free plans, side by side" % " vs ".join(names)


def desc_of(recs, names):
    bits = []
    for r in recs:
        fp = r.get("free_plan") or {}
        line = render.free_line(r)
        line = re.sub(r"^Free: ", "", line).strip().rstrip(".")
        iso = fp.get("read_date")
        when = (" (read %s)" % cp.long_date(iso)) if iso else ""
        bits.append("%s free: %s%s" % (r["name"], line, when))
    text = "; ".join(bits) + "."
    text = text[:300]
    return ("Is %s better than %s for free? " % (names[0], names[1]) if len(names) == 2 else "") + text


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
    cu_text = {"allowed": "Commercial use allowed on free, as the vendor states it.",
               "not_allowed": "Commercial use not allowed on free, as the vendor states it.",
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
    ld = render.ld_breadcrumbs([
        ("FreePlan Lab", BASE),
        ("Compare", BASE + "compare.html"),
        (" vs ".join(names), BASE + "compare/" + slug + ".html"),
    ])
    h1 = ("Is %s better than %s for free?" % (names[0], names[1]) if len(names) == 2
          else "%s: which free plan goes further?" % " vs ".join(names))
    h = render.head(src, "../../x", title, desc)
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
       "verdict": html.escape(cp.verdict(recs)),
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
