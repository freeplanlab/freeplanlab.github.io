#!/usr/bin/env python3
"""Regression tests for _build/stamp_lastmod.py.

Run: python3 _build/test_stamp_lastmod.py

Each test builds a throwaway site root in a temporary directory with one page that carries the same
technical furniture as the real ones (an asset cache-buster and the design system's injected script,
taken from the module that injects it), seeds a stamp, then changes exactly one thing and checks
what the stamp does about it.
"""
import contextlib
import datetime
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import render  # noqa: E402  the build, for the exact script bodies it injects
import stamp_lastmod as S  # noqa: E402

PAGE = "videos.html"
SEED = "2026-12-30"


def retired_body(index=0):
    """A body the build has injected, taken from the tool's own record of them.

    The fixture's page is written with one of these, because that is the situation the tests are
    about: the page keeps the body the build wrote earlier while render.py moves on. Building the
    page from render's current body instead would make the page carry something the tool has not
    been told to expect, and the test would pass or fail for the wrong reason.
    """
    if not S.RETIRED:
        raise AssertionError("RETIRED is empty, so there is no body to represent the page the build "
                             "wrote earlier; this fixture cannot model the situation")
    return S.RETIRED[index]


def two_distinct_retired_bodies():
    """Two different bodies from RETIRED, or a failure that says why the test cannot run.

    Nothing here assumes the tuple's order or its length: it looks for two bodies that actually
    differ, and refuses to run a comparison that would compare a body with itself.
    """
    distinct = []
    for body in S.RETIRED:
        if body not in distinct:
            distinct.append(body)
    if len(distinct) < 2:
        raise AssertionError(
            "RETIRED holds %d distinct script body/bodies, so the upgrade test has nothing to "
            "compare; it needs two different bodies to model the build rewriting its script"
            % len(distinct))
    return distinct[0], distinct[1]


def page_text(design_ver=25, injected=None):
    """A page shaped like the real ones: an asset link with a version, some copy, and a script
    block the build injected."""
    if injected is None:
        injected = retired_body(0)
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
        "%s\n"
        "</body>\n"
        "</html>\n" % (design_ver, injected)
    )


class StampTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.tmp, "data"))
        self._root, self._store, self._pages, self._uncovered = S.ROOT, S.STORE, S.PAGES, S.uncovered
        import sitemap
        self._sitemap_root = sitemap.ROOT
        sitemap.ROOT = self.tmp
        S.ROOT = self.tmp
        S.STORE = os.path.join(self.tmp, "data", "lastmod.json")
        S.PAGES = (PAGE,)
        S.uncovered = lambda *a, **k: []  # the coverage check has its own tests
        self.write(PAGE, page_text())
        self.write("index.html", page_text())  # an exempt page, for the coverage tests
        code, out = self.run_stamp(["--date", SEED, "--seed", "--only", PAGE])
        self.assertEqual(code, 0, out)

    def tearDown(self):
        S.ROOT, S.STORE, S.PAGES, S.uncovered = self._root, self._store, self._pages, self._uncovered
        import sitemap
        sitemap.ROOT = self._sitemap_root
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
        with open(S.STORE, encoding="utf-8") as f:
            data = json.load(f)
        record = data["pages"][PAGE]
        for key, value in fields.items():
            if value is None:
                record.pop(key, None)
            else:
                record[key] = value
        with open(S.STORE, "w", encoding="utf-8") as f:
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
    def test_injected_script_upgraded_is_ignored(self):
        """The build writing a different version of its own script is not a content change.

        The page keeps the body it was written with; the build has since injected the other retired
        body. Both are recognised, so nothing moves - and the two bodies are asserted different, so
        the test cannot pass by comparing a body with itself.
        """
        before, after = two_distinct_retired_bodies()
        self.assertNotEqual(before, after)
        self.write(PAGE, page_text(injected=before))
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.write(PAGE, page_text(injected=after))  # the build rewrote the block
        code, out = self.run_check()
        self.assertEqual(code, 0, out)

    def test_injected_script_removed_is_ignored(self):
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

    # -- a hand-written script is page content, whatever selectors it uses -------------------
    def test_hand_written_script_with_the_design_selectors_is_page_content(self):
        script = (
            "<script>\n(function(){\n"
            "  var els=document.querySelectorAll('.fresh[data-checked]');\n"
            "  if(!('IntersectionObserver' in window)){return}\n"
            "  var t=document.querySelectorAll('.tnew[data-added]');\n"
            "})();\n</script>\n")
        self.write(PAGE, page_text().replace("</body>", script + "</body>"))
        code, out = self.run_stamp([])
        self.assertEqual(code, 0, out)
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        # one word changed inside that hand-written block is a content edit, and the stamp must move
        self.write(PAGE, self.read().replace("var t=document", "var t2=document", 1))
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertIn("changed since its lastmod stamp", out)

    # -- what the sitemap says about a page it cannot date -----------------------------------
    def test_sitemap_keeps_the_recorded_date_when_the_page_changed(self):
        import sitemap
        self.write(PAGE, page_text().replace("31 shorts", "32 shorts"))
        date, note = sitemap.hand_written_date(PAGE)
        self.assertEqual(date.isoformat(), SEED)
        self.assertIn("keeping the recorded date " + SEED, note)

    def test_sitemap_falls_back_and_says_so_when_there_is_no_record(self):
        import json
        import sitemap
        with open(S.STORE, encoding="utf-8") as f:
            data = json.load(f)
        data["pages"].pop(PAGE)
        with open(S.STORE, "w", encoding="utf-8") as f:
            json.dump(data, f)
        date, note = sitemap.hand_written_date(PAGE)
        self.assertIsNone(date)
        self.assertIn("dating it from its last commit as a fallback", note)

    # -- the build's own script changing must not restamp the pages it already wrote ----------
    def change_a_number(self, text, label):
        """The same body with one number changed, or a failure that says why there is no change.

        It reads the body it is given rather than a remembered literal, so a rewrite of the script
        cannot quietly turn this into a no-op.
        """
        for match in re.finditer(r"\d+", text):
            start, end = match.span()
            was = match.group(0)
            now = str(int(was) + 1)
            if now == was:
                continue
            changed = text[:start] + now + text[end:]
            self.assertNotEqual(changed, text, "%s: the change produced identical text" % label)
            self.assertNotEqual(changed[start:start + len(now)], was,
                                "%s: the number did not change" % label)
            return changed, was, now
        self.fail("%s contains no number to change, so this test could not exercise a real change; "
                  "teach change_a_number() about the new body instead of letting it pass"
                  % label)

    def test_changing_the_generated_script_does_not_break_the_stamps(self):
        """The five pages still carry the body the build wrote yesterday; the build's body has moved
        on. The retired body is kept in the tool, so no page needs restamping."""
        before_reveal, before_v2 = render.REVEAL_JS, render.V2_JS
        reveal, reveal_was, reveal_now = self.change_a_number(before_reveal, "REVEAL_JS")
        v2, v2_was, v2_now = self.change_a_number(before_v2, "V2_JS")
        # both cases are real changes, and each is proven to be one before anything else runs
        self.assertNotEqual(reveal, before_reveal)
        self.assertNotEqual(v2, before_v2)
        self.assertIn(reveal_now, reveal)
        self.assertIn(v2_now, v2)
        try:
            render.REVEAL_JS = reveal
            render.V2_JS = v2
            self.assertEqual(render.REVEAL_JS, reveal)
            self.assertEqual(render.V2_JS, v2)
            code, out = self.run_check()
        finally:
            render.REVEAL_JS, render.V2_JS = before_reveal, before_v2
        self.assertEqual(code, 0, out)

    # -- the real date sources, not substitutes ---------------------------------------------
    def test_derived_date_reads_the_home_pages_stated_range(self):
        import sitemap
        self.write("index.html",
                   '<p class="foldnote">Checked between 19 December 2026 and 30 December 2026.</p>')
        self.assertEqual(sitemap.derived_date("index.html").isoformat(), "2026-12-30")

    def test_derived_date_is_none_when_the_home_page_states_no_range(self):
        import sitemap
        self.write("index.html", "<p>No range stated here.</p>")
        self.assertIsNone(sitemap.derived_date("index.html"))

    def test_derived_date_reads_the_newest_tool_read_date(self):
        import sitemap
        os.makedirs(os.path.join(self.tmp, "tools"), exist_ok=True)
        self.write("tools/one.html",
                   "<a href=\"https://x.example\">Read on the vendor's own page: https://x.example,"
                   " 22 December 2026</a>")
        self.write("tools/two.html",
                   "<a href=\"https://y.example\">Read on the vendor's own page: https://y.example,"
                   " 29 December 2026</a>")
        self.assertEqual(sitemap.derived_date("tools.html").isoformat(), "2026-12-29")

    def test_derived_date_is_none_when_no_tool_prints_a_date(self):
        import sitemap
        os.makedirs(os.path.join(self.tmp, "tools"), exist_ok=True)
        self.write("tools/one.html", "<p>no date on this page at all</p>")
        self.assertIsNone(sitemap.derived_date("tools.html"))

    def test_top_date_takes_the_stamp_for_a_hand_written_page(self):
        import sitemap
        date, note = sitemap.top_date(PAGE, None)
        self.assertEqual(date.isoformat(), SEED)
        self.assertIsNone(note)

    def test_top_date_prefers_a_date_the_page_prints(self):
        import sitemap
        self.write(PAGE, page_text().replace("31 shorts", "31 shorts, last checked 28 December 2026"))
        date, note = sitemap.top_date(PAGE, None)
        self.assertEqual(date.isoformat(), "2026-12-28")
        self.assertIsNone(note)

    def test_top_date_takes_the_newest_tool_date_for_the_tools_page(self):
        import sitemap
        date, note = sitemap.top_date("tools.html", datetime.date(2026, 12, 27))
        self.assertEqual(date.isoformat(), "2026-12-27")
        self.assertIsNone(note)

    def test_coverage_names_the_home_page_when_its_range_is_gone(self):
        import sitemap
        self.write("index.html", "<p>No range stated here.</p>")
        found = self._uncovered(pages=["index.html"], printed=sitemap.page_date,
                                derived=sitemap.derived_date)
        self.assertEqual(len(found), 1, found)
        self.assertIn("exempt from a stamp", found[0])
        self.assertIn("no date", found[0])

    # -- the build module itself failing to load --------------------------------------------
    def test_render_import_failure_is_reported_without_a_traceback(self):
        broken = os.path.join(self.tmp, "brokenimport")
        os.makedirs(broken)
        with open(os.path.join(broken, "render.py"), "w", encoding="utf-8") as f:
            f.write("raise RuntimeError('catalogue.json is malformed')\n")
        saved = sys.modules.pop("render", None)
        sys.path.insert(0, broken)
        try:
            code, out = self.run_check()
        finally:
            sys.path.remove(broken)
            if saved is not None:
                sys.modules["render"] = saved
        self.assertEqual(code, 2, out)
        self.assertIn("cannot import _build/render.py", out)
        self.assertIn("catalogue.json is malformed", out)
        self.assertNotIn("Traceback", out)

    # -- sitemap.main() end to end: what it prints and what it writes ------------------------
    TOP_PAGES = ("index.html", "tools.html", "videos.html", "compare.html", "trends.html",
                 "ask.html", "whats-new.html", "licence.html", "resets.html", "export.html",
                 "how-we-check.html")

    def make_site(self):
        """The pages sitemap.main() walks, in the throwaway root. videos.html is left exactly as
        setUp stamped it; every other hand-written page has no stamp, which is the other case."""
        for name in self.TOP_PAGES:
            self.write(name, page_text())
        self.write("index.html",
                   '<p class="foldnote">Checked between 19 December 2026 and 30 December 2026.</p>')
        for name in ("licence.html", "resets.html", "export.html"):
            self.write(name, page_text().replace(
                "31 shorts", "31 shorts, last checked 11 December 2026"))

    def init_git(self, day):
        """A real repository in the throwaway root, so the commit fallback has something to read."""
        env = dict(os.environ,
                   GIT_AUTHOR_DATE=day + "T12:00:00", GIT_COMMITTER_DATE=day + "T12:00:00",
                   GIT_AUTHOR_NAME="test", GIT_AUTHOR_EMAIL="test@example.com",
                   GIT_COMMITTER_NAME="test", GIT_COMMITTER_EMAIL="test@example.com")
        for argv in (["git", "init", "-q"], ["git", "add", "-A"],
                     ["git", "commit", "-q", "-m", "seed"]):
            subprocess.run(argv, cwd=self.tmp, check=True, env=env)

    def run_sitemap(self):
        """(stdout, stderr, the sitemap.xml main() wrote)."""
        import sitemap
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            sitemap.main()
        with open(os.path.join(self.tmp, "sitemap.xml"), encoding="utf-8") as f:
            return out.getvalue(), err.getvalue(), f.read()

    def test_sitemap_main_keeps_the_recorded_date_and_warns(self):
        self.make_site()
        self.write(PAGE, page_text().replace("31 shorts", "32 shorts"))  # the stamped page changed
        out, err, xml = self.run_sitemap()
        self.assertIn("keeping the recorded date " + SEED, err)
        self.assertIn("<loc>https://freeplanlab.github.io/videos.html</loc><lastmod>%s</lastmod>"
                      % SEED, xml)

    def test_sitemap_main_uses_the_git_fallback_when_there_is_no_record(self):
        import json
        self.make_site()
        with open(S.STORE, encoding="utf-8") as f:  # the page has no stamp at all
            store = json.load(f)
        store["pages"].pop(PAGE)
        with open(S.STORE, "w", encoding="utf-8") as f:
            json.dump(store, f)
        self.init_git("2026-12-20")
        out, err, xml = self.run_sitemap()
        self.assertIn("%s has no lastmod stamp" % PAGE, err)
        self.assertIn("dating it from its last commit as a fallback", err)
        self.assertIn("<loc>https://freeplanlab.github.io/videos.html</loc><lastmod>2026-12-20</lastmod>",
                      xml)

    def test_sitemap_falls_back_without_a_traceback_when_the_build_will_not_load(self):
        import sitemap
        broken = os.path.join(self.tmp, "brokenimport2")
        os.makedirs(broken)
        with open(os.path.join(broken, "render.py"), "w", encoding="utf-8") as f:
            f.write("raise RuntimeError('catalogue.json is malformed')\n")
        saved = sys.modules.pop("render", None)
        sys.path.insert(0, broken)
        try:
            date, note = sitemap.hand_written_date(PAGE)
        finally:
            sys.path.remove(broken)
            if saved is not None:
                sys.modules["render"] = saved
        self.assertIsNone(date)
        self.assertIn("cannot import _build/render.py", note)
        self.assertIn("dating it from its last commit as a fallback", note)
        self.assertNotIn("Traceback", note)

    # -- when every stamped page fails at once ----------------------------------------------
    def test_all_pages_changing_at_once_points_at_the_generated_script(self):
        import json
        self.write("trends.html", page_text())
        S.PAGES = (PAGE, "trends.html")
        code, out = self.run_stamp(["--date", SEED, "--seed", "--only", "trends.html"])
        self.assertEqual(code, 0, out)
        # both pages change at once, the way a change to render.py's script would make them look
        self.write(PAGE, page_text().replace("31 shorts", "32 shorts"))
        self.write("trends.html", page_text().replace("17 episodes", "18 episodes"))
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertIn("Every stamped page changed at once", out)
        self.assertIn("RETIRED", out)
        self.assertIn("Do not restamp the pages", out)

    def test_one_page_changing_does_not_point_at_the_generated_script(self):
        self.write("trends.html", page_text())
        S.PAGES = (PAGE, "trends.html")
        code, out = self.run_stamp(["--date", SEED, "--seed", "--only", "trends.html"])
        self.assertEqual(code, 0, out)
        self.write(PAGE, page_text().replace("31 shorts", "32 shorts"))
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertNotIn("Every stamped page changed at once", out)

    # -- no file handle is left open anywhere in the import chain -----------------------------
    def test_the_suite_runs_without_resource_warnings(self):
        if os.environ.get("STAMP_TEST_INNER") == "1":
            self.skipTest("already the inner run")
        env = dict(os.environ, STAMP_TEST_INNER="1")
        result = subprocess.run([sys.executable, "-W", "error::ResourceWarning",
                                 os.path.abspath(__file__)],
                                capture_output=True, text=True, env=env, cwd=HERE)
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, output[-2000:])
        self.assertNotIn("ResourceWarning", output)
        self.assertIn("OK", result.stderr)

    # -- the coverage check ------------------------------------------------------------------
    def test_uncovered_page_is_named(self):
        self.write("plain.html", page_text())  # a page with no date of its own and no stamp
        found = self._uncovered(pages=["plain.html", "index.html", PAGE],
                                printed=lambda path: None,
                                derived=lambda name: datetime.date(2026, 12, 30))
        self.assertEqual(len(found), 1, found)
        self.assertIn("plain.html prints no date of its own", found[0])

    def test_exempt_page_whose_source_yields_no_date_is_named(self):
        found = self._uncovered(pages=["index.html"], printed=lambda path: None,
                                derived=lambda name: None)
        self.assertEqual(len(found), 1, found)
        self.assertIn("exempt from a stamp", found[0])

    def test_exempt_page_with_its_source_date_is_fine(self):
        found = self._uncovered(pages=["index.html"], printed=lambda path: None,
                                derived=lambda name: datetime.date(2026, 12, 30))
        self.assertEqual(found, [])

    def test_covered_pages_are_not_named(self):
        self.write("licence.html", page_text())  # prints its own date, so it needs no stamp
        found = self._uncovered(pages=["index.html", "licence.html", PAGE],
                                printed=lambda path: "2026-12-11" if path.endswith("licence.html") else None,
                                derived=lambda name: datetime.date(2026, 12, 30))
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
