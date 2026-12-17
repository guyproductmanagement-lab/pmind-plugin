"""Tests for core/scripts/deslop_claims.py: claims, not tokens. Run: python3 -m unittest discover -s core/scripts/tests"""
import contextlib
import io
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import deslop_claims as C  # noqa: E402
import deslop_facts as F  # noqa: E402

# The two misses of the first skill baseline (2026-12-17), each a fact-check pass and an added claim.
STATUS = ("- **Risks:** One risk worth highlighting is the mail service limit of 500 emails per hour, "
          "which is tracked in EXP-112 and could potentially affect larger accounts that have a lot of recipients.\n"
          "- **Timeline:** General availability is targeted for May 5, assuming that no major blockers arise.\n")
TEAM = ("- **Alignment:** North-star alignment achieved w/ design (Omar) re: schedule picker.\n"
        "**Bottom line:** We're positioned to drive meaningful impact for admins.\n")


def kinds(rows):
    return [(r[1], r[2]) for r in rows]


class ClaimsTest(unittest.TestCase):
    def test_new_range_on_a_known_number(self):
        out = "- Risk: the mail service limit of 500 emails per hour (EXP-112) could delay sends for accounts with over 500 recipients.\n"
        self.assertIn(("range", "over 500"), kinds(C.check(out, [STATUS])))

    def test_number_moved_to_another_noun(self):
        out = "- Risk: accounts with 500 recipients could be affected (EXP-112).\n"
        self.assertIn(("number", "500 recipients"), kinds(C.check(out, [STATUS])))

    def test_new_actor(self):
        out = "Omar and I agreed on the schedule picker.\n"
        self.assertIn(("actor", "i"), kinds(C.check(out, [TEAM])))

    def test_new_condition(self):
        out = "Beta starts April 14 if the pilot accounts confirm.\n"
        self.assertIn("condition", [k for k, _ in kinds(C.check(out, ["Beta starts on April 14 with the pilot accounts.\n"]))])

    def test_new_qualifier(self):
        out = "All pilot accounts confirmed the beta.\n"
        self.assertIn(("qualifier", "all"), kinds(C.check(out, ["3 of the 4 pilot accounts confirmed the beta.\n"])))

    def test_unmapped_clause(self):
        out = "Pricing doubles next quarter.\n"
        self.assertIn("unmapped", [k for k, _ in kinds(C.check(out, [TEAM]))])

    def test_faithful_cuts_are_clean(self):
        good = ("- Risk: the mail service caps at 500 emails/hour (EXP-112), which could affect large accounts with many recipients.\n"
                "- GA targeted for May 5, barring major blockers.\n")
        self.assertEqual(C.check(good, [STATUS]), [])
        self.assertEqual(C.check("Hey everyone,\n\nOmar from design aligned on the schedule picker.\n", [TEAM]), [])

    def test_runs_on_short_text(self):
        self.assertTrue(C.check("Over 500 recipients.\n", ["500 emails per hour, many recipients.\n"]))

    def test_facts_cli_runs_the_claim_check(self):
        d = pathlib.Path(tempfile.mkdtemp())
        (d / "before.md").write_text(TEAM, encoding="utf-8")
        (d / "after.md").write_text("Omar and I agreed on the schedule picker.\n", encoding="utf-8")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = F.main([str(d / "after.md"), str(d / "before.md")])
        self.assertEqual(rc, 1)
        self.assertIn("ADDED CLAIMS", buf.getvalue())

    def test_cli_usage(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(C.main([]), 3)


if __name__ == "__main__":
    unittest.main()
