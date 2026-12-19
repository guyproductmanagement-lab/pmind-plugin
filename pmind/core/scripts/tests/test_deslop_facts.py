"""Tests for core/scripts/deslop_facts.py: attributed quotes, counts, the shared quote locate, and
the CLI (deslop_facts.py and deslop_facts.py verify).
Run: py -3 core/scripts/tests/test_deslop_facts.py   (python3 on Mac and Linux)"""

from __future__ import annotations

import os
import pathlib
import subprocess
import sys
import tempfile
import time
import unittest

HERE = pathlib.Path(__file__).resolve().parent
SCRIPTS = HERE.parent
sys.path.insert(0, str(SCRIPTS))
import deslop_facts as F  # noqa: E402

CALL = """# Call with Northwind, 2026-10-02

## Transcript

Dana Reyes: The export takes forty minutes every Monday and we hate waiting for it.
Sam Ortiz: We could move the export to Sunday night instead.
Dana Reyes: Then nobody checks it until Tuesday anyway.
"""

UNLABELLED = """## Transcript

[00:01 microphone] The export takes forty minutes every Monday.
"""


class Tmp(unittest.TestCase):
    def setUp(self):
        self.dir = pathlib.Path(tempfile.mkdtemp(prefix="facts-", dir=os.environ.get("PM_BRAIN_TEST_TMP") or None))
        (self.dir / "source").mkdir()
        self.call = self.dir / "source" / "northwind-call.md"
        self.call.write_text(CALL, encoding="utf-8")

    def claims(self, text, paths=None):
        lib = F.Library([self.call] if paths is None else paths, self.dir)
        return [(no, kind) for no, kind, _i, _m, _l in F.claim_problems(text, lib)]


class Quotes(Tmp):
    def test_quote_in_the_speakers_turn_passes(self):
        self.assertEqual(self.claims('Dana Reyes said "we hate waiting for it" in [the call](source/northwind-call.md).'), [])

    def test_quote_in_another_speakers_turn_fails(self):
        self.assertEqual(self.claims('Dana Reyes said "move the export to Sunday night" ([call](source/northwind-call.md))'),
                         [(1, "speaker")])

    def test_trailing_name_and_no_link_searches_every_source(self):
        self.assertEqual(self.claims('"move the export to Sunday night" (Sam Ortiz)'), [])
        self.assertEqual(self.claims('"move the export to Sunday night" (Dana Reyes)'), [(1, "speaker")])

    def test_role_in_brackets_is_not_the_speaker(self):
        thread = self.dir / "source" / "thread.md"
        thread.write_text("**Lior (CS):** Which is it?\n\n**Omer (Eng):** Also: \"30 days stays.\"\n\n"
                          "Speaker 1 (Dana Reyes): we hate waiting for it\n", encoding="utf-8")
        self.assertEqual(self.claims('Omer said "30 days stays."', [thread]), [])
        self.assertEqual(self.claims('Lior said "30 days stays."', [thread]), [(1, "speaker")])
        self.assertEqual(self.claims('Dana Reyes said "we hate waiting for it"', [thread]), [])

    def test_quote_not_in_the_named_transcript(self):
        other = self.dir / "source" / "other.md"
        other.write_text("Lee Park: Something else entirely was said here.\n", encoding="utf-8")
        text = 'Dana Reyes said "we hate waiting for it" ([call](source/other.md))'
        self.assertEqual(self.claims(text, [self.call, other]), [(1, "quote")])

    def test_entry_line_covers_the_blockquotes_under_it(self):
        text = ("- Northwind call, 2026-10-02, Dana Reyes, [call](source/northwind-call.md)\n"
                '  > "nobody checks it until Tuesday"\n'
                '  > "move the export to Sunday night"\n')
        self.assertEqual(self.claims(text), [(3, "speaker")])

    def test_cut_quote_pieces_in_order(self):
        self.assertEqual(self.claims('Dana Reyes: "The export takes forty minutes ... we hate waiting" '
                                     '[call](source/northwind-call.md)'), [])
        self.assertEqual(self.claims('Dana Reyes: "we hate waiting ... The export takes forty minutes" '
                                     '[call](source/northwind-call.md)'), [(1, "quote")])

    def test_unlabelled_transcript_is_a_note_not_a_failure(self):
        self.call.write_text(UNLABELLED, encoding="utf-8")
        self.assertEqual(self.claims('Dana Reyes said "the export takes forty minutes" [call](source/northwind-call.md)'),
                         [(1, "note")])

    def test_unreadable_named_transcript(self):
        self.assertEqual(self.claims('Dana Reyes said "we hate waiting for it" [call](source/missing.md)'), [(1, "quote")])

    def test_scare_quote_with_no_speaker_or_source_is_skipped(self):
        self.assertEqual(self.claims('The "single pane of glass" pitch did not land.'), [])


class Counts(Tmp):
    def test_inline_list_must_match(self):
        self.assertEqual(self.claims("We heard it on 3 calls (Northwind, Globex, Initech)."), [])
        self.assertEqual(self.claims("We heard it on 3 calls (Northwind, Globex)."), [(1, "count")])

    def test_colon_list_repeats(self):
        self.assertEqual(self.claims("Asked for exports: 3 (Northwind, Globex, Northwind)"), [(1, "count")])

    def test_bullets_under_the_claim(self):
        ok = "Heard on 2 calls:\n- Northwind, 2026-10-02\n  - detail, not an item\n- Globex, 2026-10-05\n"
        bad = "Heard on 3 calls:\n- Northwind, 2026-10-02\n- Globex, 2026-10-05\n"
        self.assertEqual(self.claims(ok), [])
        self.assertEqual(self.claims(bad), [(1, "count")])

    def test_accounts_count_distinct_first_fields(self):
        text = "3 accounts asked:\n- Northwind, call 1\n- Northwind, call 2\n- Globex, call 1\n"
        self.assertEqual(self.claims(text), [(1, "count")])
        self.assertEqual(self.claims(text.replace("3 accounts", "2 accounts")), [])


class Locate(unittest.TestCase):
    def test_whole_words_only(self):
        hay = F.norm("We concatenate the files.")
        self.assertIsNone(F.locate(hay, "cat")[0])
        self.assertIsNotNone(F.locate(hay, "Concatenate THE files")[0])

    def test_added_fact_check_uses_it(self):
        src = F.Sources(["Dana said: we hate waiting for it, every Monday."])
        self.assertEqual(F.check('Dana said "we hate waiting ... every Monday".', src), [])
        self.assertEqual([k for _n, k, _i, _l in F.check('Dana said "we love waiting".', src)], ["quote"])

    def test_has_claims_is_linear(self):
        # The old ship-check regex backtracked exponentially on an unclosed quote of many words.
        bad = '"' + "word " * 40000
        t = time.perf_counter()
        self.assertFalse(F.has_claims(bad))
        self.assertLess(time.perf_counter() - t, 1.0)
        self.assertTrue(F.has_claims('She said "this is four words" today'))
        self.assertTrue(F.has_claims("Heard on 12 calls"))


class Cli(Tmp):
    def run_script(self, name, *args):
        env = dict(os.environ, PYTHONIOENCODING="utf-8", HOME=str(self.dir), USERPROFILE=str(self.dir))
        for var in ("PM_BRAIN_CONFIG", "BRAIN_CONFIG", "PM_BRAIN_HOME", "CLAUDE_CONFIG_DIR"):
            env.pop(var, None)
        return subprocess.run([sys.executable, str(SCRIPTS / name), *map(str, args)], capture_output=True,
                              text=True, encoding="utf-8", env=env, cwd=str(self.dir))

    def test_facts_cli_flags_a_wrong_speaker(self):
        rw = self.dir / "rewrite.md"
        rw.write_text('Sam Ortiz said "we hate waiting for it" ([call](source/northwind-call.md))\n', encoding="utf-8")
        r = self.run_script("deslop_facts.py", rw, self.call)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("WRONG (1)", r.stdout)
        self.assertIn("Dana Reyes's turns", r.stdout)

    def test_verify_runs_from_the_cli(self):
        before, after = self.dir / "before.md", self.dir / "after.md"
        before.write_text("In order to ship, Northwind Bank needs 1,200 seats by 2026-11-01, really.\n", encoding="utf-8")
        after.write_text("Northwind Bank needs 1,200 seats by 2026-11-01.\n", encoding="utf-8")
        r = self.run_script("deslop_facts.py", "verify", before, after, "--floor", "10")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASSED", r.stdout)
        after.write_text("Northwind needs seats soon.\n", encoding="utf-8")
        r = self.run_script("deslop_facts.py", "verify", before, after, "--quiet")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_title_case_title_is_not_a_name(self):
        """A hype title's Title Case words are not names; a heading's are, and a run used in the body is."""
        self.assertEqual(F.name_set("Exciting News: Group By Is Here!\n\nIt was built by Dana Levi.\n"), {"Dana Levi"})
        self.assertIn("Acme Corp", F.name_set("## Plan for Acme Corp\n\nWe ship Friday.\n"))
        self.assertIn("Acme Corp", F.name_set("**We Ship To Acme Corp Today**\n\nThen Acme Corp signs.\n"))

    def test_budget_and_draft_floor(self):
        """budget prints the most a rewrite of a draft may hold; verify --draft fails a cut under 100 minus it."""
        before = self.dir / "draft.md"
        before.write_text(" ".join(["word"] * 50) + " Northwind needs 1,200 seats.\n", encoding="utf-8")
        r = self.run_script("deslop_facts.py", "budget", before, "--target", "40")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Input: 54 words. Write at most 21 words", r.stdout)
        r = self.run_script("deslop_facts.py", "budget", before, "--target", "40", "--cap", "15")
        self.assertIn("Write at most 15 words (the cap for this kind", r.stdout)
        r = self.run_script("deslop_facts.py", "budget", before, "--target", "40", "--cap", "55")
        self.assertIn("Write at most 21 words", r.stdout)
        after = self.dir / "after.md"
        after.write_text(" ".join(["word"] * 20) + " Northwind needs 1,200 seats.\n", encoding="utf-8")
        r = self.run_script("deslop_facts.py", "verify", before, after, "--floor", "0", "--cap", "20")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("the cap is 20", r.stdout)
        r = self.run_script("deslop_facts.py", "verify", before, after, "--floor", "0", "--cap", "23")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        r = self.run_script("deslop_facts.py", "verify", before, after, "--floor", "0", "--cap", "24")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(F.budget("one two three four five six seven eight nine ten", 40), (10, 4))
        # A quote counts toward the length: the reader reads it.
        self.assertEqual(F.budget('one two three "four five six seven" eight nine ten', 40), (10, 4))
        # A fact list lifts a cap that cannot hold its facts, never above the input.
        self.assertEqual(F.budget_k(359, 143, cap=55, facts=11)[0], 88)
        self.assertEqual(F.budget_k(359, 143, cap=55, facts=3)[0], 55)
        self.assertEqual(F.budget_k(30, 12, cap=None, facts=9)[0], 30)
        facts = self.dir / "facts.txt"
        facts.write_text("# facts\nNorthwind\n\n1,200 seats\nFriday\n", encoding="utf-8")
        r = self.run_script("deslop_facts.py", "budget", before, "--target", "40", "--cap", "15", "--facts", facts)
        self.assertIn("Write at most 24 words (3 facts at 8 words each", r.stdout)
        after = self.dir / "cut.md"
        after.write_text(" ".join(["word"] * 30) + " Northwind needs 1,200 seats.\n", encoding="utf-8")
        r = self.run_script("deslop_facts.py", "verify", before, after, "--draft", "--quiet")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        after.write_text("Northwind needs 1,200 seats.\n", encoding="utf-8")
        r = self.run_script("deslop_facts.py", "verify", before, after, "--draft", "--quiet")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class Weekdays(unittest.TestCase):
    """A weekday named with a date must be that date's weekday (plain Opus caught a wrong one, deslop did not)."""
    TODAY = __import__("datetime").date(2026, 12, 18)

    def probs(self, text):
        return [(p[1], p[2], p[3]) for p in F.weekday_problems(text, self.TODAY)]

    def test_wrong_weekday_flagged(self):
        self.assertEqual(self.probs("- Launches Tuesday the 6th (January)"),
                         [("Tuesday the 6th", "Tuesday", "Wednesday")])
        self.assertEqual(self.probs("Dev starts Monday the 29th"), [("Monday the 29th", "Monday", "Tuesday")])
        self.assertEqual(len(self.probs("Tuesday, January 6, 2027 and Tue 2027-01-06")), 2)

    def test_right_weekday_and_no_date_pass(self):
        for ok in ("Launches Wednesday the 6th", "Monday, December 21, 2026", "Sunday the 20th",
                   "handed over in Tuesday's review", "Friday 9:30 standup",
                   "Launches Wednesday the 6th. Vela, muted since March, unmuted."):
            self.assertEqual(self.probs(ok), [], ok)

    def test_name_in_a_cut_hype_title_still_counts(self):
        before = "Welcome Maren Holt Today!\n\nShe joins the team on the platform today and will be working with us here."
        after = "She joins the platform team today."
        ok, rc, lines = F.verify(before, after, 10)
        self.assertEqual(rc, 1)
        self.assertTrue(any("Maren Holt" in ln for ln in lines))

    def test_verify_notes_it_without_failing(self):
        before = "Alert digest launches Tuesday the 6th (January) for every tenant we have today, all of them."
        after = "Alert digest launches Tuesday the 6th (January)."
        ok, rc, lines = F.verify(before, after, 10, today=self.TODAY)
        self.assertTrue(ok)
        self.assertTrue(any("is a Wednesday, not a Tuesday" in ln for ln in lines))
        self.assertTrue(lines[-1].startswith("PASSED"))


if __name__ == "__main__":
    unittest.main(verbosity=1)
