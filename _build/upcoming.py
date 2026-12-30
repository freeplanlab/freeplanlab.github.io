#!/usr/bin/env python3
"""The "Coming up" block on videos.html.

A scheduled upload plays nothing and has no public thumbnail, so it never becomes a card: a
card here would be a dead link. Instead each scheduled upload gets a plain line, date, time,
kind, title and tool, with no href at all. When the sweep sees one go public on the channel,
it passes its id here with --live, the line is dropped from data/upcoming.json, and the sweep
places the real card in the same pass.

  python3 _build/upcoming.py                    render the block from data/upcoming.json
  python3 _build/upcoming.py --live ID,ID       drop those ids first, then render
  python3 _build/upcoming.py --check            exit 1 if the block is out of date
"""
import datetime
import html
import json
import os
import sys
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "upcoming.json")
PAGE = os.path.join(ROOT, "videos.html")
START = "<!--upcoming:start-->"
END = "<!--upcoming:end-->"
# the block sits after the Shorts grid and before the closing note
ANCHOR = '  <p class="sect-sub" style="margin-top:30px">Each new episode adds pages'


def load():
    with open(DATA, encoding="utf-8") as f:
        return json.load(f)


def save(doc):
    with open(DATA, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=1, ensure_ascii=False)
        f.write("\n")


def when(iso, time):
    d = datetime.date.fromisoformat(iso)
    return "%s %d %s %d &middot; %s" % (
        d.strftime("%a"), d.day, d.strftime("%B"), d.year, html.escape(time))


def today():
    return datetime.datetime.now(ZoneInfo("Africa/Cairo")).date()


def prune_overdue(doc):
    """A scheduled line stays up for the whole of its own day, then comes off the next
    morning: a past date under "Coming up" reads as broken, and hiding it silently would
    hide a real miss. main() prints what came off so the sweep can report it."""
    now = today()
    keep, gone = [], []
    for it in doc.get("items") or []:
        if not it.get("date"):
            keep.append(it)          # no date yet, so it cannot be overdue
            continue
        d = datetime.date.fromisoformat(it["date"])
        (gone if d < now else keep).append(it)
    doc["items"] = keep
    return gone


def render(doc):
    items = [i for i in (doc.get("items") or []) if i.get("date")]
    undated = [i for i in (doc.get("items") or []) if not i.get("date")]
    if not items and not undated:
        return START + "\n" + END
    out = [START]
    out.append('  <div class="sec-h" style="margin-top:44px"><h2>Coming up</h2>'
               '<span class="mono" style="font-size:13px;color:#8C8477;white-space:nowrap">'
               '%d scheduled</span></div>' % len(items))
    out.append('  <p class="sect-sub">Scheduled, not public yet, so nothing here opens. '
               'Each line turns into a card above, with its player, in the same pass that finds it '
               'live on the channel.</p>')
    out.append('  <ol style="list-style:none;margin:18px 0 0;padding:0;'
               'border-top:1px solid rgba(28,22,12,.10)">')
    for it in items:
        out.append('    <li style="padding:14px 0;border-bottom:1px solid rgba(28,22,12,.10)">')
        out.append('      <div class="mono" style="font-size:12px;letter-spacing:.06em;'
                   'color:#8C8477;text-transform:uppercase">%s &middot; %s</div>'
                   % (when(it["date"], it["time"]),
                      "Episode" if it.get("kind") == "episode" else "Short"))
        out.append('      <div style="font-weight:600;margin-top:4px">%s</div>'
                   % html.escape(it["title"]))
        out.append('      <div style="font-size:13px;color:#6F675B;margin-top:3px">%s</div>'
                   % html.escape(it.get("tool") or ""))
        out.append('    </li>')
    out.append('  </ol>')
    if undated:
        out.append('  <p class="sect-sub" style="margin-top:18px">Planned, with no date set yet, '
                   'so it is not counted above:</p>')
        out.append('  <ul style="list-style:none;margin:8px 0 0;padding:0">')
        for it in undated:
            out.append('    <li style="padding:10px 0;border-bottom:1px solid rgba(28,22,12,.10)">')
            out.append('      <div class="mono" style="font-size:12px;letter-spacing:.06em;'
                       'color:#8C8477;text-transform:uppercase">Date to be set &middot; %s</div>'
                       % ("Episode" if it.get("kind") == "episode" else "Short"))
            out.append('      <div style="font-weight:600;margin-top:4px">%s</div>' % html.escape(it["title"]))
            out.append('      <div style="font-size:13px;color:#6F675B;margin-top:3px">%s</div>'
                       % html.escape(it.get("tool") or ""))
            out.append('    </li>')
        out.append('  </ul>')
    out.append(END)
    return "\n".join(out)


def main():
    args = sys.argv[1:]
    doc = load()
    live = []
    if "--live" in args:
        live = [x.strip() for x in args[args.index("--live") + 1].split(",") if x.strip()]
    if live:
        before = len(doc["items"])
        doc["items"] = [i for i in doc["items"] if i.get("id") not in live]
        dropped = before - len(doc["items"])
        if dropped:
            save(doc)
        print("dropped %d scheduled line(s) now public: %s"
              % (dropped, ", ".join(live)))
    gone = prune_overdue(doc)
    if gone:
        save(doc)
        for it in gone:
            print("overdue, off the block: %s %s, %s (%s), never went public"
                  % (it["date"], it["time"], it["title"], it["id"]))
    block = render(doc)
    text = open(PAGE, encoding="utf-8").read()
    if START in text and END in text:
        i = text.index(START)
        j = text.index(END) + len(END)
        new = text[:i] + block + text[j:]
    else:
        if ANCHOR not in text:
            print("videos.html: anchor paragraph not found, block not inserted", file=sys.stderr)
            return 2
        new = text.replace(ANCHOR, block + "\n" + ANCHOR, 1)
    if "--check" in args:
        if new != text:
            print("videos.html: Coming up block is out of date", file=sys.stderr)
            return 1
        print("Coming up block is current: %d scheduled line(s), %d without a date"
              % (sum(1 for i in doc["items"] if i.get("date")),
                 sum(1 for i in doc["items"] if not i.get("date"))))
        return 0
    if new != text:
        with open(PAGE, "w", encoding="utf-8") as f:
            f.write(new)
    dated = [i for i in doc["items"] if i.get("date")]
    undated = [i for i in doc["items"] if not i.get("date")]
    print("Coming up: %d scheduled line(s), %d episode(s), %d short(s); %d without a date"
          % (len(dated),
             sum(1 for i in dated if i.get("kind") == "episode"),
             sum(1 for i in dated if i.get("kind") == "short"),
             len(undated)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
