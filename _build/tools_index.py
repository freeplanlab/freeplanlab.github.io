#!/usr/bin/env python3
"""Keep the tools page findable: category tags, the filter chips and the
"most covered on the channel" row, all derived from what the site already says.

- data-tags on every card comes from TAGS below (one card can sit in two).
- the chips and their counts are written from the cards themselves.
- the featured row counts the channel's own video titles in videos.html, so the
  claim is the channel's coverage, not a guess about popularity.

Run: python3 _build/tools_index.py
"""
import glob
import os
import re
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tools_pages import KIND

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

LABEL = {
    "video": "Video", "image": "Image &amp; design", "coding": "Coding",
    "research": "Search &amp; Research", "assistants": "General assistants",
    "presentations": "Presentations", "writing": "Writing &amp; proofreading",
    "voice": "Voice", "music": "Music", "transcription": "Transcription",
    "notes": "Notes &amp; documents", "automation": "Automation",
}

ORDER = ["video", "image", "research", "coding", "assistants", "presentations",
         "writing", "voice", "music", "transcription", "notes", "automation"]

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
        name = re.search(r'<div class="nm">([^<]*)', m.group(3))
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


def set_tags(html):
    def fix(match):
        slug = match.group(1)
        tags = TAGS.get(slug)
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


def fix_counts(html):
    """Every count printed on the tools page comes from the cards on it."""
    free = len(re.findall(r'<a class="card" data-name=', html))
    paid = len(re.findall(r'<a class="card paid" data-name=', html))
    total = free + paid
    word = WORDS[paid] if paid < len(WORDS) else str(paid)
    html = re.sub(
        r'(<span class="pulse"></span>)\d+ free plans, and \d+ tools that have none',
        lambda m: "%s%d free plans, and %d tools that have none" % (m.group(1), free, paid),
        html,
    )
    html = re.sub(
        r'<div class="stamp mono">\d+ free plans and \d+ paid-only tools,',
        '<div class="stamp mono">%d free plans and %d paid-only tools,' % (free, paid),
        html,
    )
    html = re.sub(
        r'The \w+ at the bottom have no free plan at all',
        'The %s at the bottom have no free plan at all' % word,
        html,
    )
    html = re.sub(
        r'(?:The|Six|Seven|Eight) of them have no free plan at all',
        '%s of them have no free plan at all' % word.capitalize(),
        html,
    )
    html = re.sub(
        r'placeholder="Search all \d+ tools by name or by what they do"',
        'placeholder="Search all %d tools by name or by what they do"' % total,
        html,
    )
    print("counts:", free, "free,", paid, "paid,", total, "total")
    return html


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
    )[:4]
    rows = []
    for slug, (n, _starts) in ranked:
        name, line = cards.get(slug, (slug, ""))
        rows.append(
            '  <a class="card feat" href="tools/%s.html">\n'
            '    <div class="nm">%s</div>\n'
            '    <div class="tl">%s</div>\n'
            '    <div class="go mono">%d video%s on the channel</div>\n'
            "  </a>" % (slug, name, line, n, "" if n == 1 else "s")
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


def main():
    html = open(page(), encoding="utf-8").read()
    html = set_tags(html)

    titles = video_titles()
    html = fill(html, "featured", featured(html, titles))
    html = fill(html, "chips", chips(html))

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
        html = fill(html, "chips", chips(html))

    html = fix_counts(html)
    open(page(), "w", encoding="utf-8").write(html)
    print("cards tagged:", len(re.findall(r'data-tags="', html)))
    print("featured:", [s for s, _ in sorted(coverage(titles).items(), key=lambda kv: -kv[1][0])[:4]])
    print("videos counted:", len(titles))


if __name__ == "__main__":
    main()
