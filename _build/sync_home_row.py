#!/usr/bin/env python3
"""Keep the home trends row equal to the top of trends.html.

The home page shows the newest stories from the trends page: three on desktop,
four in a 2x2 grid on a phone. Every box has to be filled, so the row must
carry at least four cards, and they must be the same cards that sit at the top
of trends.html or the two pages disagree.

This script replaces the cards inside index.html's #htrack row with byte-for
-byte copies of the first N cards in trends.html. It touches nothing else in
index.html and writes the file only when something changed.

The copy is what keeps the two pages' badges equal: a card's "new" chip carries
the day the story was added and starts hidden, and the home row only gets that
when it is the same markup the trends page uses. _build/check_trend_dates.py
calls drift() so a build that forgets this step fails the tests.

Usage:
    python3 _build/sync_home_row.py          # rewrite the row if it drifted
    python3 _build/sync_home_row.py --check  # exit 1 if it has drifted
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CARDS_IN_ROW = 4

CARD = re.compile(r'  <article class="tcard">.*?</article>\n', re.S)
CARD_ANY = re.compile(r'<article class="tcard">.*?</article>', re.S)


def load(name):
    with open(os.path.join(ROOT, name), encoding='utf-8') as fh:
        return fh.read()


def rebuild(index, trends):
    """Where the row starts and ends in index.html, and the row it should hold."""
    cards = CARD.findall(trends)
    if len(cards) < CARDS_IN_ROW:
        sys.exit('trends.html holds %d cards, fewer than the %d the home row needs'
                 % (len(cards), CARDS_IN_ROW))
    want = ''.join(cards[:CARDS_IN_ROW])

    start_marker = '<div class="track" id="htrack">\n'
    start = index.find(start_marker)
    if start == -1:
        sys.exit('index.html has no #htrack row')
    body_start = start + len(start_marker)
    section_end = index.find('</section>', body_start)
    if section_end == -1:
        sys.exit('could not find the end of the home news section')

    region = index[body_start:section_end]
    found = list(CARD_ANY.finditer(region))
    if not found:
        sys.exit('the #htrack row holds no cards')
    # want already carries the two-space indent of each card, so the row is
    # rebuilt from the first card's line start: no prefix, no doubled indent,
    # and a second run changes nothing.
    new_region = want.rstrip('\n') + region[found[-1].end():]
    return body_start, new_region, section_end


def drift():
    """None when the home row is the top of trends.html, otherwise what is wrong."""
    index = load('index.html')
    trends = load('trends.html')
    body_start, new_region, section_end = rebuild(index, trends)
    if index[body_start:section_end] == new_region:
        return None
    return ('the home trends row is not the top %d cards of trends.html; '
            'run python3 _build/sync_home_row.py' % CARDS_IN_ROW)


def main():
    check_only = '--check' in sys.argv[1:]
    problem = drift()
    if problem is None:
        print('home row already matches the top %d of trends.html' % CARDS_IN_ROW)
        return
    if check_only:
        sys.exit(problem)

    index = load('index.html')
    trends = load('trends.html')
    body_start, new_region, section_end = rebuild(index, trends)
    with open(os.path.join(ROOT, 'index.html'), 'w', encoding='utf-8') as fh:
        fh.write(index[:body_start] + new_region + index[section_end:])
    print('home row synced to the top %d of trends.html' % CARDS_IN_ROW)


if __name__ == '__main__':
    main()
