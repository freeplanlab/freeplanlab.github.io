#!/usr/bin/env python3
"""Regression tests for _build/stamp_lastmod.py.

Run: python3 _build/test_stamp_lastmod.py

Each test builds a throwaway site root in a temporary directory with one page that carries the same
technical furniture as the real ones (an asset cache-buster and the design system's injected script),
seeds a stamp, then changes exactly one thing and checks what the stamp does about it.
"""
import contextlib
import datetime
import io
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stamp_lastmod as S  # noqa: E402

PAGE = "videos.html"
SEED = "2026-12-30"


def page_text(design_ver=25, script_body="var els=document.querySelectorAll('.fresh[data-checked]');"):
    """A page shaped like the real ones: an asset link with a version, some copy, and the script
    block render.py injects."""
    return (
        "<!doctype html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '<link rel="stylesheet" href="assets/style.css?v=39">\n'
        '<link rel="stylesheet" href="assets/design-v2.css?v=%d">\n'
        "</head>\n"
        '<body class="v2">\n'
        "<h1>Every video</h1>\n"
        "<p>48 cards: 17 episodes and 31 shorts, newest first.</p>\n"
        "<script>\n"
        "(function(){\n"
        "  %s\n"
        "  if(!els.length){return}\n"
        "})();\n"
        "</script>\n"
        "</body>\n"
        "</html>\n" % (design_ver, script_body)
    )


class StampTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.tmp, "data"))
        self._root, self._store, self._pages, self._uncovered = S.ROOT, S.STORE, S.PAGES, S.uncovered
        S.ROOT = self.tmp
        S.STORE = os.path.join(self.tmp, "data", "lastmod.json")
        S.PAGES = (PAGE,)
        S.uncovered = lambda *a, **k: []  # the coverage check has its own test
        self.write(PAGE, page_text())
        code, out = self.run_stamp(["--date", SEED, "--seed", "--only", PAGE])
        self.assertEqual(code, 0, out)

    def tearDown(self):
        S.ROOT, S.STORE, S.PAGES, S.uncovered = self._root, self._store, self._pages, self._uncovered
        shutil.rmtree(self.tmp, ignore_errors=True)

    # -- helpers -----------------------------------------------------------------------------
    def write(self, name, text, newline="\n"):
        with open(os.path.join(self.tmp, name), "w", encoding="utf-8", newline=newline) as f:
            f.write(text)

    def read(self):
        with open(os.path.join(self.tmp, PAGE), encoding="utf-8") as f:
            return f.read()

    def run_check(self):
        """(exit code, what the check printed)."""
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = S.main(["--check"])
        return code, out.getvalue()

    def run_stamp(self, argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = S.main(argv)
        return code, out.getvalue()

    def edit_store(self, **fields):
        import json
        path = S.STORE
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        record = data["pages"][PAGE]
        for key, value in fields.items():
            if value is None:
                record.pop(key, None)
            else:
                record[key] = value
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    # -- 1. a real content edit --------------------------------------------------------------
    def test_real_content_edit_fails_check(self):
        self.write(PAGE, page_text().replace("31 shorts", "32 shorts"))
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertIn("changed since its lastmod stamp", out)

    def test_real_content_edit_moves_the_date_when_stamped(self):
        self.write(PAGE, page_text().replace("31 shorts", "32 shorts"))
        code, out = self.run_stamp([])
        self.assertEqual(code, 0, out)
        self.assertIn("stamped %s: %s -> %s" % (PAGE, SEED, datetime.date.today().isoformat()), out)
        self.assertEqual(S.recorded_date(PAGE), datetime.date.today())
        code, out = self.run_check()
        self.assertEqual(code, 0, out)

    # -- 2. the design version only ----------------------------------------------------------
    def test_design_version_only_is_ignored(self):
        self.write(PAGE, page_text(design_ver=26))
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.assertEqual(S.recorded_date(PAGE).isoformat(), SEED)

    # -- 3. the injected script only ---------------------------------------------------------
    def test_injected_script_only_is_ignored(self):
        self.write(PAGE, page_text(script_body=(
            "var els=document.querySelectorAll('.tnew[data-added]');\n  var io=IntersectionObserver;")))
        code, out = self.run_check()
        self.assertEqual(code, 0, out)

    def test_injected_script_removed_is_ignored(self):
        import re
        text = re.sub(r"<script\b[^>]*>.*?</script>", "", self.read(), flags=re.S)
        self.write(PAGE, text)
        code, out = self.run_check()
        self.assertEqual(code, 0, out)

    # -- 4. line endings ---------------------------------------------------------------------
    def test_crlf_matches_lf(self):
        self.write(PAGE, page_text(), newline="\r\n")
        with open(os.path.join(self.tmp, PAGE), encoding="utf-8", newline="") as f:
            self.assertIn("\r\n", f.read())
        code, out = self.run_check()
        self.assertEqual(code, 0, out)

    # -- 5. the page is gone -----------------------------------------------------------------
    def test_missing_page_fails_with_a_sentence(self):
        os.remove(os.path.join(self.tmp, PAGE))
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertIn("is missing (renamed or deleted?)", out)
        self.assertNotIn("Traceback", out)

    # -- 6. a missing or malformed date ------------------------------------------------------
    def test_missing_date_fails_even_when_the_hash_matches(self):
        self.edit_store(date=None)
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertIn("missing or malformed date", out)

    def test_malformed_date_fails_even_when_the_hash_matches(self):
        self.edit_store(date="31 December 2026")
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertIn("missing or malformed date", out)

    # -- 7. a missing or malformed sha256 ----------------------------------------------------
    def test_missing_sha_fails(self):
        self.edit_store(sha256=None)
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertIn("missing or malformed sha256", out)

    def test_malformed_sha_fails(self):
        self.edit_store(sha256="abc123")
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertIn("missing or malformed sha256", out)

    # -- 8. future and backward dates --------------------------------------------------------
    def test_future_date_fails(self):
        tomorrow = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()
        self.edit_store(date=tomorrow)
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertIn("future date", out)

    def test_future_date_is_refused_by_the_stamper(self):
        tomorrow = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()
        code, out = self.run_stamp(["--date", tomorrow, "--force", "--only", PAGE])
        self.assertEqual(code, 2, out)
        self.assertIn("is in the future", out)

    def test_backward_date_is_refused_without_force(self):
        code, out = self.run_stamp(["--date", "2026-12-01", "--only", PAGE])
        self.assertEqual(code, 2, out)
        self.assertIn("move it backwards", out)
        self.assertEqual(S.recorded_date(PAGE).isoformat(), SEED)

    def test_backward_date_is_allowed_with_force(self):
        code, out = self.run_stamp(["--date", "2026-12-01", "--force", "--only", PAGE])
        self.assertEqual(code, 0, out)
        self.assertEqual(S.recorded_date(PAGE).isoformat(), "2026-12-01")

    def test_first_stamp_needs_seed(self):
        os.remove(S.STORE)
        code, out = self.run_stamp(["--date", SEED, "--only", PAGE])
        self.assertEqual(code, 2, out)
        self.assertIn("pass --seed", out)

    # -- 9. a mode-only change ---------------------------------------------------------------
    def test_mode_only_change_is_ignored(self):
        os.chmod(os.path.join(self.tmp, PAGE), 0o755)
        code, out = self.run_check()
        self.assertEqual(code, 0, out)

    # -- the coverage check ------------------------------------------------------------------
    def test_uncovered_page_is_named(self):
        self.write("plain.html", page_text())  # a page with no date of its own and no stamp
        found = self._uncovered(pages=["plain.html", "index.html", PAGE],
                                printed=lambda path: None)
        self.assertEqual(len(found), 1, found)
        self.assertIn("plain.html prints no date of its own", found[0])

    def test_covered_pages_are_not_named(self):
        self.write("licence.html", page_text())  # prints its own date, so it needs no stamp
        found = self._uncovered(pages=["index.html", "licence.html", PAGE],
                            printed=lambda path: "2026-12-11" if path.endswith("licence.html") else None)
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
