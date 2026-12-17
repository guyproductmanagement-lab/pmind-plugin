"""Tests for core/scripts/pull_check.py. Run: python3 -m unittest discover -s core/scripts/tests"""

from __future__ import annotations

import contextlib, io, json, os, shutil, sys, tempfile, unittest
from unittest import mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import pull_check as P  # noqa: E402

README = """# How many active accounts?

- Date pulled: 2026-05-04
- Answer shape: 1 row: the count
- Answer query: 01-active.sql
- Checked by: {checked}

## Files it uses

| File | What it holds |
| --- | --- |
| 01-active.sql | the count |
| 01-active.tsv | raw output |
"""


class PullCheckTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp()) / "2026-05-04-active"
        self.dir.mkdir()
        self.write("README.md", README.format(checked="audit agent, 2026-05-04, pass: joins and window right"))
        self.write("01-active.sql", "SELECT count(*) AS n FROM accounts\n")
        self.write("01-active.tsv", "n\n412\n")
        # The fire log goes next to the pull folder, never the real brain's (PM_BRAIN_CONFIG comes first).
        self.config = self.dir.parent / "brain.config.json"
        self.set_fires(self.dir.parent / "fires")
        env = mock.patch.dict(os.environ, {"PM_BRAIN_CONFIG": str(self.config)})
        env.start()
        self.addCleanup(env.stop)

    def set_fires(self, d):
        self.config.write_text(json.dumps({"brainRoot": ".", "fires": {"dir": str(d)}}), encoding="utf-8")

    def fires(self):
        d = self.dir.parent / "fires"
        return [json.loads(l) for f in sorted(d.glob("*.jsonl")) for l in f.read_text("utf-8").splitlines()] if d.is_dir() else []

    def tearDown(self):
        shutil.rmtree(self.dir.parent, ignore_errors=True)

    def write(self, name, text, rerun=True):
        """Writes the file; an output also gets the reviewer's matching re-run file unless rerun=False."""
        p = self.dir / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        if rerun and p.parent == self.dir and p.suffix in P.OUTPUT_EXT and not P.rerun_of(p.name):
            p.with_name(p.stem + P.RERUN + p.suffix).write_text(text, encoding="utf-8")
        return p

    def run_main(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = P.main([str(self.dir), *args])
        return code, out.getvalue()

    def test_clean_folder_passes(self):
        code, out = self.run_main()
        self.assertEqual(code, 0, out)
        self.assertTrue(out.strip().endswith("pull check: passed"))

    def test_checked_by_empty_or_in_sub_bullets_fails(self):
        self.write("README.md", README.format(checked="").replace(
            "- Checked by: \n", "- Checked by:\n  - audit agent, 2026-05-04, pass\n"))
        code, out = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("Checked by", out)

    def test_checked_by_placeholder_or_fail_verdict_fails(self):
        for checked in ("<reviewer agent or person>, <date>, <pass / fail and why>",
                        "audit agent, 2026-05-04, fail: join doubles rows"):
            self.write("README.md", README.format(checked=checked))
            code, _ = self.run_main()
            self.assertEqual(code, 1, checked)

    def test_scratch_subfolder_fails(self):
        self.write("scratch/00-checks.sql", "SELECT 1\n")
        code, out = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("scratch/", out)

    def test_query_without_output_or_empty_output_fails(self):
        self.write("02-check.sql", "SELECT 1\n")
        code, out = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("02-check.sql: no raw output", out)
        self.write("02-check.tsv", "n\n")
        code, out = self.run_main()
        self.assertIn("02-check.tsv: empty", out)

    def test_query_not_in_readme_fails(self):
        self.write("02-check.sql", "SELECT 1\n")
        self.write("02-check.tsv", "x\n1\n")
        code, out = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("02-check.sql: not named in the README", out)

    def test_unnumbered_file_fails(self):
        self.write("check.sql", "SELECT 1\n")
        code, out = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("check.sql: not a numbered", out)

    def test_answer_cites(self):
        ans = self.write("../answer.md", "412 active accounts (01-active.sql, checked by audit agent)\n")
        self.assertEqual(self.run_main("--answer", str(ans))[0], 0)
        ans.write_text("412 active accounts (02-other.sql)\n", encoding="utf-8")
        code, out = self.run_main("--answer", str(ans))
        self.assertEqual(code, 1)
        self.assertIn("02-other.sql", out)
        ans.write_text("412 active accounts, from a check sent to nul\n", encoding="utf-8")
        code, out = self.run_main("--answer", str(ans))
        self.assertEqual(code, 1)

    def test_answer_with_null_word_passes(self):
        ans = self.write("../answer.md", "412 active accounts, none null (01-active.sql)\n")
        self.assertEqual(self.run_main("--answer", str(ans))[0], 0)

    def test_answer_notes_numbers_no_output_holds(self):
        self.write("02-split.sql", "SELECT plan, n FROM x\n")
        self.write("02-split.tsv", "plan\tn\npro\t300\nfree\t112\n")
        self.write("README.md", README.format(checked="audit agent, 2026-05-04, pass: fine")
                   .replace("| 01-active.tsv", "| 02-split.sql | split |\n| 01-active.tsv"))
        ans = self.write("../answer.md", "412 active (01-active.sql): 300 pro, 72.8% of 412, 412 in total. "
                                         "Before filters 664 had an event (02-split.sql).\n")
        code, out = self.run_main("--answer", str(ans))
        self.assertEqual(code, 0, out)
        notes = [ln for ln in out.splitlines() if ln.startswith("note:")]
        self.assertEqual(len(notes), 1, out)
        self.assertIn("664", notes[0])

    def answer_query(self, sql, tsv, shape="one row per plan"):
        self.write("01-active.sql", sql)
        self.write("01-active.tsv", tsv)
        self.write("README.md", README.format(checked="audit agent, 2026-05-04, pass: fine")
                   .replace("1 row: the count", shape))
        return self.run_main()

    def test_answer_query_and_shape_lines_required(self):
        for line in ("- Answer query: 01-active.sql\n", "- Answer shape: 1 row: the count\n"):
            self.write("README.md", README.format(checked="audit agent, 2026-05-04, pass: fine").replace(line, ""))
            code, out = self.run_main()
            self.assertEqual(code, 1, line)
            self.assertIn(line.split(":")[0][2:], out)
        self.write("README.md", README.format(checked="audit agent, 2026-05-04, pass: fine")
                   .replace("01-active.sql\n- Checked", "02-gone.sql\n- Checked"))
        code, out = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("names no query file", out)

    def test_answer_query_total_or_context_row_fails(self):
        for label in ("TOTAL", "Total (paying)", "all", "INFO: free, not paying", "difference_pp (b - a)"):
            code, out = self.answer_query("SELECT plan, n FROM x\n", f"plan\tn\npro\t300\n{label}\t412\n")
            self.assertEqual(code, 1, label)
            self.assertIn("total or context row", out)
        code, out = self.answer_query("SELECT plan, n FROM x\n", "plan\tn\npro\t300\nAll Hands Co\t112\n")
        self.assertEqual(code, 0, out)

    def test_answer_query_rollup_fails(self):
        code, out = self.answer_query("SELECT plan, sum(n) FROM x GROUP BY ROLLUP (plan)\n", "plan\tn\npro\t300\n")
        self.assertEqual(code, 1)
        self.assertIn("ROLLUP", out)

    def test_answer_query_row_count_matches_shape(self):
        tsv = "country\tn\nUS\t91\nUK\t39\nFR\t23\nDE\t20\n"
        code, out = self.answer_query("SELECT country, n FROM x\n", tsv, shape="3 rows: top 3 countries, count each")
        self.assertEqual(code, 1)
        self.assertIn("4 rows, but the Answer shape pins 3", out)
        code, out = self.answer_query("SELECT country, n FROM x LIMIT 3\n", tsv.rsplit("DE", 1)[0],
                                      shape="3 rows: top 3 countries, count each")
        self.assertEqual(code, 0, out)
        code, out = self.answer_query("SELECT country, n FROM x\n", tsv, shape="one row per country")
        self.assertEqual(code, 0, out)

    def test_answer_must_name_answer_query(self):
        self.write("02-split.sql", "SELECT plan, n FROM x\n")
        self.write("02-split.tsv", "plan\tn\npro\t300\n")
        self.write("README.md", README.format(checked="audit agent, 2026-05-04, pass: fine")
                   .replace("| 01-active.tsv", "| 02-split.sql | split |\n| 01-active.tsv"))
        ans = self.write("../answer.md", "300 pro (02-split.sql)\n")
        code, out = self.run_main("--answer", str(ans))
        self.assertEqual(code, 1)
        self.assertIn("does not name its answer query 01-active.sql", out)

    def test_output_without_rerun_fails(self):
        (self.dir / "01-active.rerun.tsv").unlink()
        code, out = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("01-active.tsv: no re-run file", out)

    def test_rerun_must_match_saved_output(self):
        self.write("01-active.rerun.tsv", "n\n413\n")
        code, out = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("01-active.rerun.tsv: the re-run does not match 01-active.tsv (different rows)", out)
        self.write("01-active.rerun.tsv", "count\n412\n")
        self.assertIn("different header", self.run_main()[1])
        self.write("01-active.rerun.tsv", "n\n412\n412\n")
        self.assertIn("2 rows, the saved output 1", self.run_main()[1])

    def test_rerun_rows_in_any_order_pass(self):
        self.write("01-active.tsv", "plan\tn\npro\t300\nfree\t112\n", rerun=False)
        self.write("01-active.rerun.tsv", "plan\tn\nfree\t112\npro\t300\n")
        self.assertNotIn("re-run", self.run_main()[1])

    def test_rerun_json_compares_parsed(self):
        self.write("01-active.json", '{"n": 412, "plan": "pro"}', rerun=False)
        (self.dir / "01-active.tsv").unlink()
        (self.dir / "01-active.rerun.tsv").unlink()
        self.write("01-active.rerun.json", '{"plan":"pro","n":412}')
        self.assertEqual(self.run_main()[0], 0)
        self.write("01-active.rerun.json", '{"plan":"pro","n":411}')
        self.assertIn("a different result", self.run_main()[1])

    def test_rerun_without_saved_output_fails_and_is_no_stray_file(self):
        self.write("02-gone.rerun.tsv", "n\n1\n")
        code, out = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("02-gone.rerun.tsv: re-run file with no saved output", out)
        self.assertNotIn("not a numbered", out)

    def test_rerun_is_no_source_of_answer_numbers(self):
        self.write("02-extra.rerun.tsv", "n\n999\n")  # a re-run file only: 999 must still be a note
        ans = self.write("../answer.md", "412 active accounts, 999 before filters (01-active.sql)\n")
        _, out = self.run_main("--answer", str(ans))
        self.assertTrue(any("999" in ln for ln in out.splitlines() if ln.startswith("note:")), out)
        (self.dir / "02-extra.rerun.tsv").unlink()
        ans.write_text("412 active accounts (01-active.sql, 01-active.rerun.tsv)\n", encoding="utf-8")
        code, out = self.run_main("--answer", str(ans))
        self.assertEqual(code, 1)
        self.assertIn("the reviewer's re-run", out)

    def test_fire_line_per_problem_kind_and_a_failed_write_changes_nothing(self):
        self.assertEqual(self.run_main()[0], 0)
        self.assertEqual(self.fires(), [], "a pass logs nothing")
        (self.dir / "01-active.rerun.tsv").unlink()
        self.write("02-more.sql", "SELECT 1\n")
        code, out = self.run_main()
        self.assertEqual(code, 1)
        got = [{k: v for k, v in f.items() if k not in ("date", "machine", "platform")} for f in self.fires()]
        self.assertEqual(got, [
            {"mod": "pull_check", "check": "pull-check", "answer": "block", "detail": "no-output x1: 2026-05-04-active"},
            {"mod": "pull_check", "check": "pull-check", "answer": "block", "detail": "rerun x1: 2026-05-04-active"}])
        blocked = self.dir.parent / "blocked"
        blocked.write_text("a file, so no folder can be made under it", encoding="utf-8")
        self.set_fires(blocked / "fires")
        self.assertEqual(self.run_main(), (code, out))

    def test_usage(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(P.main([]), 2)
            self.assertEqual(P.main([str(self.dir / "nope")]), 2)


if __name__ == "__main__":
    unittest.main()
