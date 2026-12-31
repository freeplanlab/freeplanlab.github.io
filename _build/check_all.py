#!/usr/bin/env python3
"""Run the site's validation checks, in the order they should run.

There was no single command for this: each check was invoked on its own, which is how one of them
gets forgotten. This runs all five the same way each one runs alone, and fails if any of them fails:

  1. data/validate.py                 the catalogue records
  2. _build/check_trend_dates.py      the trend chips, and the home row against trends.html
  3. _build/check_hand_kept.py        the pages the build does not regenerate
  4. _build/stamp_lastmod.py --check  the lastmod stamps on the hand-written pages
  5. _build/stamp_lastmod.py --check-history  each stamp date against the day its page last changed
  6. _build/test_stamp_lastmod.py     the regression tests for that store

Run: python3 _build/check_all.py

Every check here is read-only, so a failure leaves the tree exactly as it was.
_build/sync_dates.py is deliberately not in the list: it writes pages, so it stays a separate
pre-push step rather than a check.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

CHECKS = (
    ("catalogue records", (os.path.join(ROOT, "data", "validate.py"),)),
    ("trend dates and the home row", (os.path.join(HERE, "check_trend_dates.py"),)),
    ("hand-kept pages", (os.path.join(HERE, "check_hand_kept.py"),)),
    ("lastmod stamps", (os.path.join(HERE, "stamp_lastmod.py"), "--check")),
    ("lastmod dates against page history", (os.path.join(HERE, "stamp_lastmod.py"), "--check-history")),
    ("lastmod regression tests", (os.path.join(HERE, "test_stamp_lastmod.py"),)),
)


def main():
    failed = []
    for name, argv in CHECKS:
        print("== " + name, flush=True)
        result = subprocess.run([sys.executable] + list(argv), cwd=ROOT)
        if result.returncode != 0:
            failed.append(name)
    print()
    if failed:
        print("FAIL: " + ", ".join(failed))
        return 1
    print("OK: %d checks passed" % len(CHECKS))
    return 0


if __name__ == "__main__":
    sys.exit(main())
