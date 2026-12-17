#!/usr/bin/env python3
"""One page per kind of tool: video, image, voice, writing, coding, automation, search.

Every tool keeps its own page; these are the layer above them. The cards are
copied verbatim from tools.html, so a limit or a date never appears twice in two
different forms. Each tool sits in exactly one kind, the one it is mainly used
for, from KIND in tools_pages.py.

Run: python3 _build/section_pages.py
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from tools_pages import KIND, KINDFILE, KINDLABEL, KINDORDER  # noqa: E402

KINDS = [
    ("video", "Tools that make or edit moving pictures, from a prompt to a browser editor."),
    ("image", "Tools that generate or edit still images and design work."),
    ("research", "Search and research tools that answer from sources rather than guessing."),
    ("coding", "Assistants and environments for writing and shipping code."),
    ("assistants", "The general-purpose chat assistants, the ones that are not built for one job."),
    ("presentations", "Tools whose job is turning notes into slides."),
    ("writing", "Tools that produce or correct written copy."),
    ("voice", "Text turned into speech."),
    ("music", "Tools that make music and songs."),
    ("transcription", "Tools that turn speech into a written record."),
    ("notes", "The AI inside a notes and documents workspace."),
    ("automation", "Tools that connect your apps and run the work for you."),
]


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def cards(html):
    out = {}
    for m in re.finditer(r'  <a class="card[^"]*"[^>]*href="tools/([a-z0-9-]+)\.html">.*?</a>\n', html, re.S):
        out.setdefault(m.group(1), m.group(0))
    return out


def head(src, slug, name, desc):
    h = src[: src.index("</head>") + len("</head>")]
    h = h.replace('<link rel="canonical" href="https://freeplanlab.github.io/tools.html">',
                  '<link rel="canonical" href="https://freeplanlab.github.io/tools/%s.html">' % slug)
    h = re.sub(r"<title>.*?</title>", "<title>%s | FreePlan Lab</title>" % name, h, count=1, flags=re.S)
    h = re.sub(r'(<meta name="description" content=")[^"]*(")', lambda m: m.group(1) + desc + m.group(2), h, count=1)
    h = re.sub(r'(<meta property="og:title" content=")[^"]*(")', lambda m: m.group(1) + name + " | FreePlan Lab" + m.group(2), h, count=1)
    h = re.sub(r'(<meta property="og:description" content=")[^"]*(")', lambda m: m.group(1) + desc + m.group(2), h, count=1)
    h = re.sub(r'(<meta name="twitter:title" content=")[^"]*(")', lambda m: m.group(1) + name + " | FreePlan Lab" + m.group(2), h, count=1)
    h = re.sub(r'(<meta name="twitter:description" content=")[^"]*(")', lambda m: m.group(1) + desc + m.group(2), h, count=1)
    h = h.replace("https://freeplanlab.github.io/tools.html", "https://freeplanlab.github.io/tools/%s.html" % slug)
    h = h.replace('href="assets/', 'href="../assets/').replace('src="assets/', 'src="../assets/')
    return h


def chrome(src, marker, end):
    i = src.index(marker)
    j = src.index(end, i) + len(end)
    return src[i:j].replace('href="assets/', 'href="../assets/').replace('src="assets/', 'src="../assets/') \
                   .replace('href="index.html"', 'href="../index.html"') \
                   .replace('href="tools.html"', 'href="../tools.html"') \
                   .replace('href="videos.html"', 'href="../videos.html"') \
                   .replace('href="compare.html"', 'href="../compare.html"') \
                   .replace('href="trends.html"', 'href="../trends.html"') \
                   .replace('href="ask.html"', 'href="../ask.html"') \
                   .replace('href="whats-new.html"', 'href="../whats-new.html"')


def main():
    src = read(os.path.join(ROOT, "tools.html"))
    by_slug = cards(src)
    header = chrome(src, '<header class="site">', "</header>")
    footer = chrome(src, '<footer class="site">', "</footer>")

    groups = {}
    for slug, kind in KIND.items():
        groups.setdefault(kind, []).append(slug)
    # keep the order the cards have on the tools page
    order = [m.group(1) for m in re.finditer(r'href="tools/([a-z0-9-]+)\.html"', src)]

    for kind, blurb in KINDS:
        slug_file = KINDFILE[kind]
        label = KINDLABEL[kind]
        mine = [s for s in order if KIND.get(s) == kind]
        mine = list(dict.fromkeys(mine))
        cards_html = "".join(
            by_slug[s].replace('href="tools/%s.html"' % s, 'href="%s.html"' % s) for s in mine if s in by_slug
        )
        n = len(mine)
        import datetime as _dt
        _dates = []
        for sl in mine:
            if sl in by_slug:
                mm = re.search(r"Checked (\d{1,2} [A-Za-z]+ \d{4})", by_slug[sl])
                if mm:
                    _dates.append(mm.group(1))
        newest = max(_dates, key=lambda d: _dt.datetime.strptime(d, "%d %B %Y")) if _dates else "17 December 2026"
        name = "%s tools" % label
        desc = "%d %s with the free-plan limit that decides whether you can use them today, each read on the company's own page." % (n, name)
        others = "".join(
            '<a class="chip%s" href="%s.html">%s <span class="cnum">%d</span></a>'
            % (' aria-pressed="true"' if k == kind else '', KINDFILE[k], KINDLABEL[k],
               len([s for s in dict.fromkeys(order) if KIND.get(s) == k]))
            for k, _ in KINDS
        )
        page = (
            head(src, slug_file, name, desc)
            + "\n<body>\n" + header + """
<main>
<div class="wrap hero" style="padding-top:46px">
  <div class="kicker mono"><span class="pulse"></span>%d %s</div>
  <h1>%s, and the free limit on each.</h1>
  <p class="lede">%s Every line below is the limit on that tool's free plan, read on the company's own page on the date shown. Each tool keeps its own page.</p>
  <div class="stamp mono">Latest read in this section: <span class="chk">checked %s</span></div>
</div>
<div class="wrap">
  <div class="chips" aria-label="Other kinds of tool">%s</div>
  <div class="grid" style="margin-top:18px">
%s  </div>
  <p class="sect-sub" style="margin:18px 0 0"><a href="../tools.html">All the tools, by kind &rarr;</a></p>
</div>
</main>
""" % (n, name, label, blurb, newest, others, cards_html)
            + footer + "\n</body>\n</html>\n"
        )
        out = os.path.join(ROOT, "tools", slug_file + ".html")
        with open(out, "w", encoding="utf-8") as f:
            f.write(page)
        print("wrote", out, len(page), "bytes,", n, "tools")


if __name__ == "__main__":
    main()
