"""Tests for core/scripts/answer_check.py. Run: python3 -m unittest discover -s core/scripts/tests"""

from __future__ import annotations

import contextlib, io, json, os, shutil, sys, tempfile, unittest
from unittest import mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import answer_check as A  # noqa: E402


class AnswerCheckTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / "decisions").mkdir()
        (self.root / "decisions/2026-01-05-export.md").write_text("# Decision record: export\n", encoding="utf-8")
        (self.root / "drafts").mkdir()
        # The fire log goes into this folder, never the real brain's (lib.find_config reads PM_BRAIN_CONFIG first).
        self.config = self.root / "brain.config.json"
        self.set_fires(self.root / "fires")
        env = mock.patch.dict(os.environ, {"PM_BRAIN_CONFIG": str(self.config)})
        env.start()
        self.addCleanup(env.stop)

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def set_fires(self, d):
        self.config.write_text(json.dumps({"brainRoot": ".", "fires": {"dir": str(d)}}), encoding="utf-8")

    def fires(self):
        d = self.root / "fires"
        return [json.loads(l) for f in sorted(d.glob("*.jsonl")) for l in f.read_text("utf-8").splitlines()] if d.is_dir() else []

    def run_on(self, text, *extra):
        f = self.root / "drafts/answer.md"
        f.write_text(text, encoding="utf-8")
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = A.main([str(f), "--brain", str(self.root), *extra])
        return code, out.getvalue(), err.getvalue(), f

    def test_keeps_cited_lines_and_drops_the_rest(self):
        code, out, err, _ = self.run_on(
            "## Answer\n"
            "- We ship export first  [src: decision](../decisions/2026-01-05-export.md)\n"
            "- Customers love it\n"
            "- Birch asked for it  [src: said, Birch CSM, 2026-01-02]\n"
            "- See `decisions/2026-01-05-export.md` § Background\n")
        self.assertEqual(code, 0)
        self.assertIn("We ship export first", out)
        self.assertIn("Birch asked for it", out)
        self.assertIn("decisions/2026-01-05-export.md` § Background", out)
        self.assertNotIn("Customers love it", out)
        self.assertIn("dropped (no source): - Customers love it", err)

    def test_broken_link_is_struck_and_its_line_dropped(self):
        code, out, err, _ = self.run_on("- Export is late  [src: plan](../knowledge/nowhere.md)\n"
                                        "- Export ships first  [src: d](../decisions/2026-01-05-export.md)\n")
        self.assertIn("broken link ../knowledge/nowhere.md", err)
        self.assertNotIn("Export is late", out)

    def test_hunch_and_chat_only_are_no_source(self):
        code, out, _, _ = self.run_on("- I think so  [src: hunch, Sam, 2026-01-05]\n- Said here  [src: chat only]\n")
        self.assertEqual(code, 1)
        self.assertEqual(out.strip(), A.NOT_IN)

    def test_sentences_in_a_paragraph_are_judged_one_by_one(self):
        code, out, _, _ = self.run_on(
            "Export goes first [d](../decisions/2026-01-05-export.md). Everyone agrees. "
            "Sam said so [src: said, Sam, 2026-01-04].\n")
        self.assertEqual(code, 0)
        self.assertIn("Export goes first", out)
        self.assertIn("Sam said so", out)
        self.assertNotIn("Everyone agrees", out)

    def test_empty_heading_goes_and_write_puts_it_back(self):
        code, out, _, f = self.run_on("## Kept\n- ok [d](../decisions/2026-01-05-export.md)\n\n## Empty\n- nope\n",
                                      "--write")
        self.assertNotIn("## Empty", out)
        self.assertEqual(f.read_text(encoding="utf-8"), out)

    def test_fire_line_per_drop_reason_and_a_failed_write_changes_nothing(self):
        text = "- ok [d](../decisions/2026-01-05-export.md)\n- Customers love it\n- And more\n"
        code, out, err, _ = self.run_on(text)
        got = self.fires()
        self.assertEqual(len(got), 1, got)
        line = {k: v for k, v in got[0].items() if k not in ("date", "machine", "platform")}
        self.assertEqual(line, {"mod": "answer_check", "check": "answer-check", "answer": "warn",
                                "detail": "no source x2: answer.md"})
        self.assertRegex(got[0]["date"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$")
        code2, _, _, _ = self.run_on("- nope\n")
        self.assertEqual(code2, 1)
        self.assertEqual({k: self.fires()[-1][k] for k in ("answer", "detail")},
                         {"answer": "block", "detail": "not in the sources: answer.md"})
        blocked = self.root / "blocked"
        blocked.write_text("a file, so no folder can be made under it", encoding="utf-8")
        self.set_fires(blocked / "fires")
        self.assertEqual(self.run_on(text)[:3], (code, out, err))

    def test_usage(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(A.main([]), 2)


if __name__ == "__main__":
    unittest.main(verbosity=1)
