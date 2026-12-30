#!/usr/bin/env python3
"""Keep the tools page findable: category tags, the filter chips and the
"most covered on the channel" row, all derived from what the site already says.

- data-tags on every card comes from TAGS below (one card can sit in two).
- the chips and their counts are written from the cards themselves.
- the featured row counts the channel's own video titles in videos.html, so the
  claim is the channel's coverage, not a guess about popularity.

Run this after _build/render.py: render_tools rewrites every card from its existing markup and
drops the data-tags it does not own, so the tags, chips and featured row go down last.

Run: python3 _build/tools_index.py
"""
import glob
import os
import re
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tools_pages import KIND
from catalogue import KINDLABEL as LABEL, KINDORDER as ORDER, check as catalogue_check
from catalogue import SECTIONS as _SECTIONS
import json as _json
# closed on the way out: render.py imports this module, and anything that keeps running after that
# import (the lastmod stamp check) would otherwise see this read reported as a ResourceWarning
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'marks.json'),
          encoding="utf-8") as _f:
    MARKS = _json.load(_f)


def band(slug, name):
    m = MARKS.get(slug) or {}
    f = m.get("file", "")
    if f and m.get("plate") == "none":
        return '    <div class="cband bare"><img src="assets/%s" alt="%s"></div>' % (f, name.replace('"', "&quot;"))
    if f:
        return '    <div class="cband"><span class="plate"><img src="assets/%s" alt="%s"></span></div>' % (
            f, name.replace('"', "&quot;"))
    return '    <div class="cband"><span class="cname">%s</span></div>' % name


def nm_line(slug, name):
    """The name line: a symbol is repeated beside the name, a wordmark is not, because the band
    above already carries it and a wordmark shrunk to an icon beside the name is a defect."""
    m = MARKS.get(slug) or {}
    f = m.get("file", "")
    if f and m.get("kind") == "sym":
        return '<div class="nm"><img class="ic" src="assets/%s" alt="">%s</div>' % (f, name)
    return '<div class="nm">%s</div>' % name

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

TAGS = {
    "chatgpt": ["writing"],
    "gemini": ["writing"],
    "gemini-notebook": ["research"],
    "zapier": ["automation"],
    "gamma": ["writing"],
    "elevenlabs": ["voice"],
    "antigravity": ["coding"],
    "grok-build": ["coding"],
    "claude": ["writing", "coding"],
    "suno": ["voice"],
    "runway": ["video", "image"],
    "canva": ["video", "image"],
    "otter": ["research", "voice"],
    "descript": ["video", "voice"],
    "github-copilot": ["coding"],
    "leonardo": ["image"],
    "bolt": ["coding"],
    "heygen": ["video"],
    "synthesia": ["video"],
    "perplexity": ["research"],
    "veed": ["video"],
    "ideogram": ["image"],
    "jasper": ["writing"],
    "beautiful-ai": ["writing"],
    "notion-ai": ["writing", "research"],
    "luma": ["video", "image"],
    "capcut": ["video"],
    "grammarly": ["writing"],
    "invideo": ["video"],
    "krea": ["image", "video"],
    "firefly": ["image", "video"],
    "designer": ["image"],
    "vids": ["video"],
}



# what a video title has to contain for it to count as coverage of that tool
MATCH = {
    "chatgpt": ["chatgpt"],
    "gemini": ["gemini", "gems"],
    "gemini-notebook": ["notebooklm", "gemini notebook"],
    "zapier": ["zapier"],
    "gamma": ["gamma"],
    "elevenlabs": ["elevenlabs"],
    "antigravity": ["antigravity"],
    "grok-build": ["grok build", "cursor"],
    "claude": ["claude"],
    "suno": ["suno"],
    "runway": ["runway"],
    "canva": ["canva"],
    "otter": ["otter"],
    "descript": ["descript"],
    "github-copilot": ["copilot"],
    "leonardo": ["leonardo"],
    "bolt": ["bolt"],
    "heygen": ["heygen"],
    "synthesia": ["synthesia"],
    "perplexity": ["perplexity"],
    "veed": ["veed"],
    "ideogram": ["ideogram"],
    "jasper": ["jasper"],
    "beautiful-ai": ["beautiful"],
    "notion-ai": ["notion"],
    "luma": ["luma"],
    "capcut": ["capcut"],
    "grammarly": ["grammarly"],
    "invideo": ["invideo"],
    "krea": ["krea"],
    "firefly": ["firefly"],
    "designer": ["designer"],
    "vids": ["vids", "google vids"],
}


def page():
    return os.path.join(ROOT, "tools.html")


def tool_cards(html):
    """slug -> (name, one-liner) from the cards on the page."""
    out = {}
    for m in re.finditer(
        r'<a class="card[^"]*"[^>]*data-name="([^"]*)"[^>]*href="tools/([a-z0-9-]+)\.html">(.*?)</a>',
        html,
        re.S,
    ):
        name = re.search(r'<div class="nm">(?:<img[^>]*alt="([^"]*)"[^>]*>)?([^<]*)', m.group(3))
        if name:
            nm = (name.group(1) or name.group(2) or "").strip()
            name = type("M", (), {"group": lambda self, i, _v=nm: _v})()
        line = re.search(r'<div class="tl">([^<]*)', m.group(3))
        out[m.group(2)] = (
            name.group(1).strip() if name else m.group(1),
            line.group(1).strip() if line else "",
        )
    return out


def video_titles():
    html = open(os.path.join(ROOT, "videos.html"), encoding="utf-8").read()
    return [t.strip() for t in re.findall(r'<h3 class="vt">([^<]*)</h3>', html)]


def coverage(titles):
    counts = {}
    for slug, needles in MATCH.items():
        n = 0
        starts = 0
        for title in titles:
            low = title.lower()
            if any(needle in low for needle in needles):
                n += 1
                if any(low.startswith(needle) or low.startswith("google " + needle) for needle in needles):
                    starts += 1
        if n:
            counts[slug] = (n, starts)
    return counts


DERIVED = {}
for _s in _SECTIONS:
    for _t in _s['tools']:
        _rec = _t.get('record') or {}
        _tags = [_s['id']] + [k for k in (_rec.get('also_in') or []) if k != _s['id']]
        DERIVED.setdefault(_t['slug'], [])
        DERIVED[_t['slug']] += [k for k in _tags if k not in DERIVED[_t['slug']]]


def tags_for(slug):
    """The hand list first, then the section the card sits in: no card is left without a tag."""
    return TAGS.get(slug) or DERIVED.get(slug) or []


def set_tags(html):
    def fix(match):
        slug = match.group(1)
        tags = tags_for(slug)
        if not tags:
            return match.group(0)
        block = match.group(0)
        kind = KIND.get(slug, "")
        if "data-name=" not in block:
            return re.sub(r'\s*data-kind="[^"]*"', '', block, count=1)
        if "data-tags=" in block:
            block = re.sub(r'data-tags="[^"]*"', 'data-tags="%s"' % " ".join(tags), block, count=1)
            if "data-kind=" in block:
                block = re.sub(r'data-kind="[^"]*"', 'data-kind="%s"' % kind, block, count=1)
            else:
                block = block.replace('data-tags="', 'data-kind="%s" data-tags="' % kind, 1)
            return block
        return block.replace(
            'href="tools/%s.html"' % slug,
            'data-tags="%s" href="tools/%s.html"' % (" ".join(tags), slug),
            1,
        )

    return re.sub(
        r'<a class="card[^"]*"(?=[^>]*href="tools/([a-z0-9-]+)\.html")[^>]*>',
        fix,
        html,
    )


WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
         "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
         "seventeen", "eighteen", "nineteen", "twenty"]


def card_stats(html):
    """Counts from the cards' own status: a free plan, no free plan at all, no free plan for new
    accounts (a named exception the record states), and not verified yet.

    The status is read rather than the class, because a card can carry the paid styling and still
    not belong to the tools that have no free plan at all.
    """
    free = paid = newacc = unver = 0
    for m in re.finditer(r'<a class="card[^"]*"[^>]*data-name="[^"]*"[^>]*data-status="([^"]*)"', html):
        status = m.group(1)
        if status == "paid":
            paid += 1
        elif status == "paidnew":
            newacc += 1
        elif status == "unv":
            unver += 1
        else:
            free += 1
    return free, paid, newacc, unver, free + paid + newacc + unver


def fix_counts(html):
    """Every count printed on the tools page comes from the cards on it."""
    free, paid, newacc, unver, total = card_stats(html)
    word = WORDS[paid] if paid < len(WORDS) else str(paid)
    paid_only = paid + newacc
    html = re.sub(
        r'(<span class="pulse"></span>)\d+ free plans, and \d+ tools that have none',
        lambda m: "%s%d free plans, and %d tools that have none" % (m.group(1), free, paid),
        html,
    )
    html = re.sub(
        r'<div class="stamp mono">\d+ free plans and \d+ paid-only tools,',
        '<div class="stamp mono">%d free plans and %d paid-only tools,' % (free, paid_only),
        html,
    )
    html = re.sub(
        r'(?:The|Six|Seven|Eight|Nine|Ten) of them have no free plan at all',
        '%s of them have no free plan at all' % word.capitalize(),
        html,
    )
    html = re.sub(r'\d+ are listed but not verified yet', '%d are listed but not verified yet' % unver, html)
    html = re.sub(
        r'placeholder="Search all \d+ tools by name or by what they do"',
        'placeholder="Search all %d tools by name or by what they do"' % total,
        html,
    )
    return html


PAID_HEAD = re.compile(
    r'\n[ \t]*<h2 id="paid"[^>]*>.*?</h2>[ \t]*\n[ \t]*<p class="sect-sub"[^>]*>.*?</p>',
    re.S,
)


def drop_empty_paid(html):
    """The "Paid only, no free plan" heading is printed above nothing.

    Every paid tool sits inside its own category section, so when no card stands under this heading
    it and its one-line intro go: a heading with an empty section under it reads as a page that lost
    its content.
    """
    m = re.search(r'<h2 id="paid"', html)
    if not m:
        return html
    rest = html[m.start():]
    nxt = rest.find('id="qGrid"')
    block = rest if nxt < 0 else rest[:nxt]
    if 'class="card' in block:
        return html
    return PAID_HEAD.sub("", html, count=1)


def chips(html):
    counts = {t: 0 for t in ORDER}
    total = 0
    for m in re.finditer(r'data-kind="([^"]*)"', html):
        total += 1
        t = m.group(1)
        if t:
            counts[t] = counts.get(t, 0) + 1
    out = ['<div class="chips" id="catChips" role="group" aria-label="Filter by category">']
    out.append(
        '<button class="chip" type="button" data-tag="all" aria-pressed="true">All <span class="cnum">%d</span></button>'
        % total
    )
    for t in ORDER:
        if counts.get(t):
            out.append(
                '<button class="chip" type="button" data-tag="%s" aria-pressed="false">%s <span class="cnum">%d</span></button>'
                % (t, LABEL[t], counts[t])
            )
    out.append("</div>")
    return "\n  ".join(out)


def featured(html, titles):
    cards = tool_cards(html)
    counts = coverage(titles)
    ranked = sorted(
        counts.items(),
        key=lambda kv: (-kv[1][0], -kv[1][1], cards.get(kv[0], ("", ""))[0].lower()),
    )[:3]
    rows = []
    for slug, (n, _starts) in ranked:
        name, line = cards.get(slug, (slug, ""))
        rows.append(
            '  <a class="card feat" href="tools/%s.html">\n'
            '%s\n'
            '    <div class="u-line">%d video%s on the channel</div>\n'
            '    %s\n'
            '    <div class="tl">%s</div>\n'
            '    <span class="u-more">Read the page <span aria-hidden="true">\u2192</span></span>\n'
            "  </a>" % (slug, band(slug, name), n, "" if n == 1 else "s",
                        nm_line(slug, name), line)
        )
    gemini = counts.get("gemini", (0, 0))[0]
    words = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight"}
    lead = "Gemini has %s; the rest here have their own." % words.get(gemini, str(gemini))
    return (
        '<section class="wrap" id="featured" style="padding-top:6px">\n'
        '  <div class="sec-h"><h2>Most covered on the channel</h2>'
        '<a class="seelink mono" href="videos.html">All %d videos &rarr;</a></div>\n'
        '  <p class="sect-sub">Counted from the channel&rsquo;s own videos: how many of the %d are about each tool. '
        "%s</p>\n"
        '  <div class="grid fgrid" style="margin-top:14px">\n%s\n  </div>\n'
        "</section>" % (len(titles), len(titles), lead, "\n".join(rows))
    )


def fill(html, name, block):
    start = "<!--%s:start-->" % name
    end = "<!--%s:end-->" % name
    if start in html:
        return re.sub(
            re.escape(start) + r".*?" + re.escape(end),
            start + "\n" + block + "\n" + end,
            html,
            flags=re.S,
        )
    return html



def sync_home_video_stat():
    """The home stat next to the tool count says exactly what it counts: the tool pages
    that play an episode. Counted from the records and checked against the pages themselves,
    so the number and the label cannot drift apart."""
    import json
    cat = json.load(open(os.path.join(ROOT, "data", "catalogue.json"), encoding="utf-8"))
    playing = []
    for t in cat["tools"]:
        if ((t.get("video") or {}).get("status") or "").lower() != "published":
            continue
        page = os.path.join(ROOT, "tools", t["slug"] + ".html")
        if os.path.exists(page) and "youtube-nocookie.com/embed" in open(page, encoding="utf-8").read():
            playing.append(t["slug"])
    n = len(playing)
    idx_path = os.path.join(ROOT, "index.html")
    idx = open(idx_path, encoding="utf-8").read()
    new, k = re.subn(r'<a href="videos\.html"><b>\d+</b>[^<]*</a>',
                     '<a href="videos.html"><b>%d</b> Pages with a Video</a>' % n, idx, count=1)
    if k:
        open(idx_path, "w", encoding="utf-8").write(new)
    print("pages playing an episode:", n, "| home stat written:", bool(k))
    return playing

def main():
    html = open(page(), encoding="utf-8").read()
    problems = catalogue_check(tool_cards(html))
    if problems:
        raise SystemExit("catalogue does not match the tools page:\n  " + "\n  ".join(problems))
    html = drop_empty_paid(set_tags(html))

    titles = video_titles()
    html = fill(html, "featured", featured(html, titles))

    # markers, added once
    if "<!--featured:start-->" not in html:
        anchor = '<div class="wrap">\n  <div class="searchwrap">'
        html = html.replace(
            anchor, "<!--featured:start-->\n<!--featured:end-->\n" + anchor, 1
        )
        html = fill(html, "featured", featured(html, titles))
    if "<!--chips:start-->" not in html:
        anchor = '<p class="sect-sub" id="searchHint"'
        html = html.replace(anchor, "<!--chips:start-->\n<!--chips:end-->\n  " + anchor, 1)
    
    # the featured row is written here, after render.py sized the rest of the page
    import render
    html = render.lazy_after_first(render.add_img_dims(html), eager=6)
    open(page(), "w", encoding="utf-8").write(html)
    print("cards tagged:", len(re.findall(r'data-tags="', html)))
    print("featured:", [s for s, _ in sorted(coverage(titles).items(), key=lambda kv: -kv[1][0])[:4]])
    print("videos counted:", len(titles))
    sync_home_video_stat()


if __name__ == "__main__":
    main()
