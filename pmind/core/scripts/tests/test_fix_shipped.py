"""Tests for core/scripts/fix_shipped.py. Run: python3 -m unittest discover -s core/scripts/tests"""

from __future__ import annotations

import contextlib, io, shutil, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import fix_shipped as F  # noqa: E402

INSIGHTS = """# What users keep showing us

## Patterns in play

<!--
### <theme, one line>
- Status: pending-promotion
-->

### Export takes too long
- Status: promoted
- Evidence:
  - Birch: export runs overnight  [src: call](../../source/interviews/2026-01-02-birch.md)
  - Fern: export times out  [src: call](../../source/interviews/2026-01-10-fern.md)
{extra}
### Nobody can find settings
- Status: retired
- Evidence:
  - Birch: lost in settings  [src: call](../../source/interviews/2026-01-02-birch.md)

## Open questions
"""

FEATURE = """# Fast export

## At a glance
- Owner: Sam
- Stage: {stage}
- Updated: {updated}

## Who it is for
- [Export takes too long](../../users/insights.md#export-takes-too-long)
- [Nobody can find settings](../../users/insights.md#nobody-can-find-settings)
"""


class FixShippedTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / "knowledge/users").mkdir(parents=True)
        (self.root / "knowledge/product/features").mkdir(parents=True)

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def brain(self, stage="live", updated="2026-02-01", extra=""):
        (self.root / "knowledge/users/insights.md").write_text(INSIGHTS.format(extra=extra), encoding="utf-8")
        (self.root / "knowledge/product/features/fast-export.md").write_text(
            FEATURE.format(stage=stage, updated=updated), encoding="utf-8")
        (self.root / "knowledge/product/features/_SCHEMA.md").write_text(
            FEATURE.format(stage="live", updated="2026-09-09"), encoding="utf-8")

    def run_main(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = F.main([str(self.root)])
        return code, buf.getvalue()

    def test_shipped_fix_flags_the_open_pain_only(self):
        self.brain()
        code, out = self.run_main()
        self.assertEqual(code, 0)
        self.assertIn("1 open pain", out)
        self.assertIn("Export takes too long | fix: Fast export (live, updated 2026-02-01)", out)
        self.assertNotIn("Nobody can find settings |", out)  # retired

    def test_not_shipped_is_silent(self):
        self.brain(stage="in build")
        self.assertIn("none", self.run_main()[1])

    def test_pain_heard_after_the_fix_is_not_asked(self):
        self.brain(updated="2026-01-05")  # Fern's call on 2026-01-10 came after
        self.assertIn("none", self.run_main()[1])

    def test_checked_line_hides_until_the_feature_moves(self):
        checked = "- Checked 2026-02-03: still open after Fast export\n"
        self.brain(extra=checked)
        self.assertIn("none", self.run_main()[1])
        self.brain(updated="2026-03-01", extra=checked)
        self.assertIn("Export takes too long |", self.run_main()[1])

    def test_section_style_links_match(self):
        """The brain's cite style: a link or bare name to insights.md, then § and the theme."""
        self.brain()
        for line in ("- Teams: [insights](../../users/insights.md) § Export takes too long, said on 3 calls",
                     "- Teams: `insights.md` § Export takes too long",
                     "- Teams: knowledge/users/insights.md § export takes too long"):
            (self.root / "knowledge/product/features/fast-export.md").write_text(
                "# Fast export\n\n## At a glance\n- Stage: live\n- Updated: 2026-02-01\n\n## Who it is for\n"
                + line + "\n", encoding="utf-8")
            out = self.run_main()[1]
            self.assertIn("Export takes too long | fix: Fast export", out, line)

    def test_section_style_unknown_theme_is_silent(self):
        self.brain()
        (self.root / "knowledge/product/features/fast-export.md").write_text(
            "# Fast export\n- Stage: live\n- Updated: 2026-02-01\n"
            "- [insights](../../users/insights.md) § Export is fine now\n", encoding="utf-8")
        self.assertIn("none", self.run_main()[1])

    def test_help_exits_0(self):
        with contextlib.redirect_stdout(io.StringIO()) as buf, self.assertRaises(SystemExit) as cm:
            F.main(["--help"])
        self.assertEqual(cm.exception.code, 0)
        self.assertIn("usage: fix_shipped.py", buf.getvalue())

    def test_anchor(self):
        self.assertEqual(F.anchor("Export takes too long, sometimes!"), "export-takes-too-long-sometimes")

    def test_no_knowledge_folder(self):
        shutil.rmtree(self.root / "knowledge")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(F.main([str(self.root)]), 2)


if __name__ == "__main__":
    unittest.main(verbosity=1)
