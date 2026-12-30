#!/usr/bin/env python3
"""Keep the card chip equal to the day the news was reported, never a deadline.

The rule on this site: the date on a trends card (the chip over the image) is
the day the company's own post was published, or the day we read the page when
the page carries no publication date. A deadline that appears inside a story is
never the chip; it stays in the body, written "Deadline: <date>". When a story
carries both, the chip is the earlier, reported date.

This script reads trends.html and the home trends row in index.html and fails
when:

  - a chip is in the future (a deadline that leaked into the chip)
  - the chip date also appears in that card's text next to deadline wording
    ("deadline", "until", "by", "closes", "closing", "ends", "expires")
  - the cards are not newest first

Run it before every push:  python3 _build/check_trend_dates.py
"""
import datetime
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

CARD = re.compile(r'<article class="tcard">.*?</article>', re.S)
CHIP = re.compile(r'<span class="tdate mono">([^<]+)</span>')
DEADLINE_WORDS = re.compile(r'deadline|until|by |closes|closing|ends|expires', re.I)


def parse(text):
    return datetime.datetime.strptime(text.strip(), "%d %B %Y").date()


def cards(path):
    html = open(path, encoding="utf-8").read()
    out = []
    for block in CARD.findall(html):
        chip = CHIP.search(block)
        if not chip:
            continue
        # the body of the card only: headline, paragraph, free-plan line.
        # The chip and the source line are not story text.
        parts = re.findall(r"<h3>(.*?)</h3>|<p>(.*?)</p>", block, re.S)
        text = " ".join(a or b for a, b in parts)
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"\s+", " ", text)
        out.append((parse(chip.group(1)), text))
    return out


def check(path, today):
    problems = []
    found = cards(path)
    for date, text in found:
        if date > today:
            problems.append("%s: chip %s is in the future" % (path, date.isoformat()))
        # the chip date written out again inside the card, near deadline wording
        short = "%d %s" % (date.day, date.strftime("%B"))
        if short in text and DEADLINE_WORDS.search(text):
            for sentence in re.split(r"(?<=[.!?])\s+", text):
                if short in sentence and DEADLINE_WORDS.search(sentence):
                    problems.append(
                        "%s: chip %s also appears in the card text as a deadline: %r"
                        % (path, date.isoformat(), sentence.strip()[:120])
                    )
    for earlier, later in zip(found, found[1:]):
        if later[0] > earlier[0]:
            problems.append(
                "%s: cards out of order, %s sits above %s"
                % (path, earlier[0].isoformat(), later[0].isoformat())
            )
    return problems


def main():
    today = datetime.date.today()
    problems = []
    for name in ("trends.html", "index.html"):
        problems += check(os.path.join(ROOT, name), today)
    # the home row must be the top cards of trends.html, badges and all: a copy that drifts
    # leaves the two pages showing different "new" chips for the same story
    import sync_home_row
    drift = sync_home_row.drift()
    if drift:
        problems.append(drift)
    if problems:
        print("FAIL")
        for p in problems:
            print(" -", p)
        return 1
    print("OK: every chip is a reported date, newest first")
    return 0


if __name__ == "__main__":
    sys.exit(main())
