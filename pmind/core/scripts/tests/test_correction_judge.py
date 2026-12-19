"""Tests for core/scripts/correction_judge.py, the model call stubbed. Run: python3 core/scripts/tests/test_correction_judge.py"""

from __future__ import annotations

import json, pathlib, shutil, subprocess, sys, tempfile, unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import correction_judge as J  # noqa: E402


def done(stdout):
    return subprocess.CompletedProcess([], 0, stdout=stdout, stderr="")


class BandTest(unittest.TestCase):
    def test_two_groups_or_a_strong_word_is_sure(self):
        self.assertEqual(J.band("x", "", ["corrects: no", "repeats: i said"]), "sure")
        self.assertEqual(J.band("x", "", ["repeats: still not"]), "sure")

    def test_one_weak_word_is_weak(self):
        for h in ("overrides: should be", "corrects: wrong", "repeats: remember", "repeats: i asked for", "overrides: not for"):
            self.assertEqual(J.band("x", "", [h]), "weak", h)

    def test_no_fire_needs_a_cue_and_a_reply_before_it(self):
        self.assertEqual(J.band("why is this here", "reply", []), "cue")
        self.assertEqual(J.band("why is this here", "", []), "none")
        self.assertEqual(J.band("add the chart please", "reply", []), "none")


class CascadeTest(unittest.TestCase):
    def test_judge_decides_unsure_only_and_rules_fill_a_gap(self):
        rows = [{"id": "a", "text": "x", "prev": "r"}, {"id": "b", "text": "why", "prev": "r"},
                {"id": "c", "text": "x", "prev": "r"}, {"id": "d", "text": "plain ask", "prev": "r"},
                {"id": "e", "text": "x", "prev": "r"}]
        hits = [["corrects: no", "repeats: i said"], [], ["overrides: should be"], [], ["overrides: should be"]]
        labels = {"a": "other", "b": "correction", "c": "other", "d": "correction"}
        # a sure (judge ignored), b cue -> judge yes, c weak -> judge no, d none (judge ignored), e weak, unjudged -> rules yes
        self.assertEqual(J.cascade(rows, hits, labels), [True, True, False, False, True])

    def test_prf(self):
        self.assertEqual(J.prf([True, True, False, False], [True, False, True, False]),
                         {"P": 0.5, "R": 0.5, "F1": 0.5, "TP": 1, "FP": 1, "FN": 1})


class JudgeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_batches_cache_and_drop_bad_labels(self):
        calls = []

        def fake(cmd, input, **kw):
            calls.append(input)
            ids = [l.split("### id ")[1] for l in input.splitlines() if l.startswith("### id ")]
            labs = [{"id": i, "label": "maybe" if i == "m3" else "correction"} for i in ids]
            return done(json.dumps({"result": "ok " + json.dumps({"labels": labs})}))

        items = [{"id": f"m{i}", "text": f"t{i}", "prev": ""} for i in range(5)]
        cache = self.tmp / "c.jsonl"
        with mock.patch.object(J.subprocess, "run", side_effect=fake):
            got = J.judged(items, cache, batch=2)
            self.assertEqual(len(calls), 3)
            self.assertEqual(sorted(got), ["m0", "m1", "m2", "m4"])
            self.assertIn(J.MODEL, " ".join(J.subprocess.run.call_args.args[0]))
            J.judged(items, cache, batch=2)
            self.assertEqual(len(calls), 3 + 1, "only m3, never labeled, goes again")

    def test_detector_hits_runs_the_rules(self):
        if not shutil.which("node"):
            self.skipTest("no node")
        hits = J.detector_hits(["no, I said shorter", "thanks, ship it"])
        self.assertTrue(hits[0])
        self.assertEqual(hits[1], [])


if __name__ == "__main__":
    unittest.main()
