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


if __name__ == "__main__":
    unittest.main(verbosity=1)
