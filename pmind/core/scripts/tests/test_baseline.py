"""Tests for core/scripts/baseline.py, with every model call stubbed. Run: python3 -m unittest discover -s core/scripts/tests"""

from __future__ import annotations

import contextlib, io, json, pathlib, shutil, sys, tempfile, unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import baseline as B  # noqa: E402
import scores as S  # noqa: E402


def stream(*events):
    return "\n".join(json.dumps(e) for e in events) + "\n"


INIT_PLAIN = {"type": "system", "subtype": "init", "skills": ["dataviz", "simplify"], "slash_commands": ["compact", "simplify"],
              "plugins": [{"name": "cc-plugin-flag"}], "mcp_servers": []}
RESULT_OK = {"type": "result", "subtype": "success", "is_error": False, "num_turns": 3, "result": "done"}


def judgment(winner, ids, x="pass", y="fail"):
    return json.dumps({"result": json.dumps({"checks": [{"id": i, "X": x, "Y": y, "why": "w"} for i in ids],
                                             "winner": winner, "reason": "r"})})


class TasksTest(unittest.TestCase):
    def test_every_frozen_task_file_is_valid(self):
        names = B.skills()
        self.assertTrue({"stress", "save", "deslop"} <= set(names), names)
        for s in names:
            spec = B.load_tasks(s)
            self.assertEqual(B.validate(spec, B.TASKS / s), [], s)

    def test_validate_names_each_problem(self):
        spec = {"skill": "x", "invoke": "/x", "skill_file": "f", "tasks": [
            {"id": "a", "prompt": "p", "rubric": [{"id": "C1"}], "setup": {"files": {"task/f.md": "nope.md"}}}]}
        out = B.validate(spec, pathlib.Path(tempfile.mkdtemp()))
        self.assertTrue(any("1 tasks" in o for o in out), out)
        self.assertTrue(any("1 rubric checks" in o for o in out), out)
        self.assertTrue(any("fixture nope.md missing" in o for o in out), out)


class CommandTest(unittest.TestCase):
    def test_arm_a_gets_the_invoke_text_and_project_settings(self):
        spec = {"invoke": "/stress"}
        task = {"prompt": "Check it."}
        self.assertEqual(B.arm_prompt(spec, task, "A"), "/stress Check it.")
        self.assertEqual(B.arm_prompt(spec, task, "B"), "Check it.")
        a, b = B.arm_command("A", "p"), B.arm_command("B", "p")
        self.assertIn("project", a)
        self.assertNotIn("--safe-mode", a)
        self.assertIn("--safe-mode", b)
        self.assertEqual(b[b.index("--setting-sources") + 1], "")
        for c in (a, b, B.judge_command()):
            self.assertEqual(c[c.index("--model") + 1], "claude-opus-5-5")
            self.assertIn("--strict-mcp-config", c)
            self.assertEqual(json.loads(c[c.index("--settings") + 1])["availableModels"][0], "claude-opus-5-5")


class PlainCheckTest(unittest.TestCase):
    names = {"stress", "save", "deslop"}
    root = pathlib.Path("D:/somewhere/brain")

    def test_clean_init_passes(self):
        self.assertEqual(B.plain_check(INIT_PLAIN, ["Read: task/a.md"], self.names, self.root), [])

    def test_brain_skill_plugin_mcp_and_path_each_fail(self):
        init = dict(INIT_PLAIN, skills=["stress"], plugins=[{"name": "context"}], mcp_servers=[{"name": "slack"}])
        out = B.plain_check(init, ["Read: D:/somewhere/brain/AGENTS.md"], self.names, self.root)
        self.assertEqual(len(out), 4, out)
        self.assertEqual(B.plain_check(None, [], self.names, self.root), ["no init event in the stream"])

    def test_brain_check_needs_the_skill(self):
        self.assertEqual(B.brain_check({"skills": [], "slash_commands": ["save"]}, "save"), [])
        self.assertTrue(B.brain_check({"skills": [], "slash_commands": []}, "save"))

    def test_parse_stream_keeps_top_level_text_and_all_tool_calls(self):
        s = stream(INIT_PLAIN,
                   {"type": "assistant", "message": {"content": [{"type": "text", "text": "hi"},
                                                                 {"type": "tool_use", "name": "Bash", "input": {"command": "git status"}}]}},
                   {"type": "assistant", "parent_tool_use_id": "t1",
                    "message": {"content": [{"type": "text", "text": "sub"}, {"type": "tool_use", "name": "Read", "input": {"file_path": "x"}}]}},
                   RESULT_OK)
        init, texts, calls, result = B.parse_stream(s)
        self.assertEqual(texts, ["hi"])
        self.assertEqual(calls, ["Bash: git status", "subagent Read: x"])
        self.assertEqual(result["num_turns"], 3)


class JudgeTest(unittest.TestCase):
    def test_unblind_maps_x_and_y_to_arms(self):
        d = {"checks": [{"id": "C1", "X": "pass", "Y": "fail"}], "winner": "X", "reason": "r"}
        u = B.unblind(d, "B")
        self.assertEqual(u["winner"], "B")
        self.assertEqual(u["checks"][0]["B"], "pass")
        self.assertEqual(u["checks"][0]["A"], "fail")
        self.assertEqual(B.unblind(dict(d, winner="tie"), "A")["winner"], "tie")

    def test_orders_that_disagree_make_a_tie(self):
        self.assertEqual(B.combine({"winner": "A"}, {"winner": "A"}), {"winner": "A", "agree": True})
        self.assertEqual(B.combine({"winner": "A"}, {"winner": "B"}), {"winner": "tie", "agree": False})

    def test_parse_judgment_rejects_missing_or_bad_checks(self):
        ok = json.dumps({"checks": [{"id": "C1", "X": "pass", "Y": "fail"}], "winner": "Y"})
        self.assertEqual(B.parse_judgment("text " + ok, ["C1"])["winner"], "Y")
        with self.assertRaises(ValueError):
            B.parse_judgment(ok, ["C1", "C2"])
        with self.assertRaises(ValueError):
            B.parse_judgment(json.dumps({"checks": [{"id": "C1", "X": "ok", "Y": "fail"}], "winner": "X"}), ["C1"])
        with self.assertRaises(ValueError):
            B.parse_judgment("no json", ["C1"])

    def test_verdict_needs_two_wins_of_three(self):
        self.assertEqual(B.verdict(2, 1, 0), B.BEATS)
        self.assertEqual(B.verdict(3, 0, 0), B.BEATS)
        self.assertEqual(B.verdict(1, 2, 0), B.NOT_BEATS)
        self.assertEqual(B.verdict(1, 0, 2), B.NOT_BEATS)
        self.assertEqual(B.tally([{"winner": "A"}, {"winner": "tie"}, {"winner": "B"}]), (1, 1, 1))


class EndToEndTest(unittest.TestCase):
    """judge on saved outputs with the model stubbed: the board, the log and the prune line."""

    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.brain = self.tmp / "brain"
        self.out = self.tmp / "out"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def outputs(self, skill, spec):
        for t in spec["tasks"]:
            for arm in "AB":
                d = self.out / "runs" / "2026-12-17" / skill / t["id"] / arm
                d.mkdir(parents=True)
                (d / "output.md").write_text(f"output of arm {arm}", encoding="utf-8")
                (d / "meta.json").write_text(json.dumps({"error": None, "check_problems": []}), encoding="utf-8")

    def test_judge_both_orders_writes_board_and_log_and_prune_lists_a_loser(self):
        spec = B.load_tasks("save")
        self.outputs("save", spec)
        calls = []

        def fake_call(cmd, cwd, timeout, stdin=None):
            calls.append(stdin)
            task = next(t for t in spec["tasks"] if t["prompt"] in stdin)
            ids = [c["id"] for c in task["rubric"]]
            x_is_a = stdin.index("output of arm A") < stdin.index("output of arm B")
            # Task 1: the judge always prefers arm B, in both orders. Task 2: always X (orders disagree).
            # Task 3: always arm A.
            if task["id"] == spec["tasks"][0]["id"]:
                return 0, judgment("Y" if x_is_a else "X", ids), ""
            if task["id"] == spec["tasks"][1]["id"]:
                return 0, judgment("X", ids), ""
            return 0, judgment("X" if x_is_a else "Y", ids), ""

        with mock.patch.object(B, "call", fake_call), mock.patch.object(B, "ROOT", self.brain), \
                contextlib.redirect_stdout(io.StringIO()) as buf:
            rc = B.cmd_judge("save", self.out, "2026-12-17", seed=1)
        self.assertEqual(rc, 0, buf.getvalue())
        self.assertEqual(len(calls), 6)
        for stdin in calls:
            self.assertNotIn("arm A", stdin.replace("output of arm A", ""))
        board = (self.brain / B.BOARD_REL).read_text("utf-8")
        self.assertIn("| save | 2026-12-17 | 1 | 1 | 1 | does not beat plain Claude |", board)
        log = [json.loads(l) for l in (self.brain / B.LOG_REL).read_text("utf-8").splitlines()]
        self.assertEqual([r.get("winner") for r in log[:3]], ["B", "tie", "A"])
        self.assertFalse(log[1]["agree"])
        self.assertEqual(log[-1]["verdict"], B.NOT_BEATS)
        self.assertEqual(B.failing_skills(self.brain), [("save", "2026-12-17", "1", "1", "1")])

        b = S.Brain(self.brain, S.dt.date(2026, 12, 17), 3, self.tmp / "claude")
        with mock.patch.object(S, "near_dups", lambda b: ([], "")), mock.patch.object(S, "dead_cites", lambda b: ([], "")):
            text = S.prune_text(b, {"sections": {s: [] for s in S.SECTIONS}})
        self.assertIn("does not beat plain Claude: skill save | baseline 2026-12-17: won 1, tied 1, lost 1", text)
        self.assertIn("never cut automatically", text)

    def test_a_winner_replaces_its_row_and_drops_off_the_prune_list(self):
        B.upsert_board(self.brain / B.BOARD_REL, "save", "2026-11-01", 0, 3, 0)
        B.upsert_board(self.brain / B.BOARD_REL, "stress", "2026-11-01", 1, 1, 1)
        B.upsert_board(self.brain / B.BOARD_REL, "save", "2026-12-17", 2, 1, 0)
        rows = B.board_rows((self.brain / B.BOARD_REL).read_text("utf-8"))
        self.assertEqual(rows["save"], ["save", "2026-12-17", "2", "1", "0", B.BEATS])
        self.assertEqual([s[0] for s in B.failing_skills(self.brain)], ["stress"])

    def test_judge_skips_a_task_whose_run_failed(self):
        spec = B.load_tasks("deslop")
        self.outputs("deslop", spec)
        bad = self.out / "runs" / "2026-12-17" / "deslop" / spec["tasks"][0]["id"] / "B" / "meta.json"
        bad.write_text(json.dumps({"error": None, "check_problems": ["plugins loaded: context"]}), encoding="utf-8")
        with mock.patch.object(B, "call", lambda *a, **k: self.fail("no model call for a failed run")), \
                mock.patch.object(B, "ROOT", self.brain), contextlib.redirect_stdout(io.StringIO()) as buf:
            rc = B.cmd_judge("deslop", self.out, "2026-12-17", only_task=spec["tasks"][0]["id"])
        self.assertEqual(rc, 1)
        self.assertIn("rerun before judging", buf.getvalue())
        self.assertFalse((self.brain / B.BOARD_REL).exists())


class SamplesTest(unittest.TestCase):
    """Two samples per arm, a versioned rubric, and compare."""
    setUp = EndToEndTest.setUp
    tearDown = EndToEndTest.tearDown

    def outputs2(self, skill, spec):
        for t in spec["tasks"]:
            for arm in ("A", "B", "A2", "B2"):
                d = self.out / "runs" / "2026-12-17" / skill / t["id"] / arm
                d.mkdir(parents=True)
                (d / "output.md").write_text(f"output of arm {arm} end", encoding="utf-8")
                (d / "meta.json").write_text(json.dumps({"error": None, "check_problems": []}), encoding="utf-8")

    def test_highest_task_version_wins_and_v1_stays(self):
        folder = self.tmp / "tasks" / "x"
        folder.mkdir(parents=True)
        for name in ("tasks.json", "tasks.v2.json", "tasks.v10.json", "tasks.vx.json"):
            (folder / name).write_text("{}", encoding="utf-8")
        with mock.patch.object(B, "TASKS", self.tmp / "tasks"):
            self.assertEqual(B.task_file("x").name, "tasks.v10.json")
        # The live file is the highest version; the frozen v1 file stays as it was and still validates.
        self.assertEqual(B.load_tasks("deslop")["version"], int(B.task_file("deslop").stem.partition(".v")[2] or 1))
        v1 = json.loads((B.TASKS / "deslop" / "tasks.json").read_text("utf-8"))
        self.assertEqual(B.validate(v1, B.TASKS / "deslop"), [])

    def test_two_pairs_per_task_and_the_task_winner(self):
        spec = B.load_tasks("save")
        self.outputs2("save", spec)
        ids_of = {t["id"]: [c["id"] for c in t["rubric"]] for t in spec["tasks"]}

        def fake_call(cmd, cwd, timeout, stdin=None):
            task = next(t for t in spec["tasks"] if t["prompt"] in stdin)
            x_is_a = stdin.index("output of arm A") < stdin.index("output of arm B")
            pair2 = "arm A2 end" in stdin
            # Task 1: B wins pair 1, A wins pair 2 (task tie). Task 2: A wins pair 1, pair 2 a tie (task A).
            # Task 3: B wins both.
            if task["id"] == spec["tasks"][0]["id"]:
                want = "A" if pair2 else "B"
            elif task["id"] == spec["tasks"][1]["id"]:
                return 0, judgment("tie" if pair2 else ("X" if x_is_a else "Y"), ids_of[task["id"]]), ""
            else:
                want = "B"
            return 0, judgment("X" if (want == "A") == x_is_a else "Y", ids_of[task["id"]]), ""

        with mock.patch.object(B, "call", fake_call), mock.patch.object(B, "ROOT", self.brain), \
                contextlib.redirect_stdout(io.StringIO()) as buf:
            rc = B.cmd_judge("save", self.out, "2026-12-17", seed=1, samples=2)
        self.assertEqual(rc, 0, buf.getvalue())
        log = [json.loads(l) for l in (self.brain / B.LOG_REL).read_text("utf-8").splitlines()]
        self.assertEqual([r.get("winner") for r in log[:3]], ["tie", "A", "B"])
        self.assertEqual(log[0]["pairs"], ["B", "A"])
        self.assertTrue((self.out / "runs" / "2026-12-17" / "save" / spec["tasks"][0]["id"] / "judge-2.json").is_file())
        self.assertIn("| save | 2026-12-17 | 1 | 1 | 1 |", (self.brain / B.BOARD_REL).read_text("utf-8"))

    def test_compare_names_new_and_old(self):
        spec = B.load_tasks("deslop")
        task = spec["tasks"][0]
        ids = [c["id"] for c in task["rubric"]]
        new, old = self.tmp / "new", self.tmp / "old"
        for d, s in ((new, "NEW"), (old, "OLD")):
            d.mkdir()
            (d / "output.md").write_text(f"output {s}", encoding="utf-8")

        def fake_call(cmd, cwd, timeout, stdin=None):
            return 0, judgment("X" if stdin.index("output NEW") < stdin.index("output OLD") else "Y", ids), ""

        out = self.tmp / "cmp.json"
        with mock.patch.object(B, "call", fake_call), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(B.cmd_compare("deslop", task["id"], new, old, out, seed=3), 0)
        rec = json.loads(out.read_text("utf-8"))
        self.assertEqual((rec["winner"], rec["agree"]), ("new", True))


class SetupTest(unittest.TestCase):
    def test_plain_git_task_with_no_base_files_gets_a_base_commit_and_origin(self):
        # The v1 save tasks hold the case (v2 and later may give every task base files).
        spec = json.loads((B.TASKS / "save" / "tasks.json").read_text("utf-8"))
        task = next(t for t in spec["tasks"] if not t["setup"].get("files"))
        tmp = pathlib.Path(tempfile.mkdtemp())
        try:
            work = tmp / "B-1"
            B.setup_work(spec, task, "B", work)
            self.assertEqual(B.git(work, "rev-list", "--count", "HEAD").stdout.strip(), "1")
            status = B.git(work, "status", "--short", "--untracked-files=all").stdout
            for dest in task["setup"]["after_commit"]:
                self.assertIn(dest, status)
            self.assertTrue(any("Pushed: no" in l for l in B.git_facts(work)))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class MeasureTest(unittest.TestCase):
    def test_facts_and_word_counts(self):
        tmp = pathlib.Path(tempfile.mkdtemp())
        try:
            (tmp / "task").mkdir()
            old = "Beta on April 14 \u2014 see EXP-112 and docs/export-spec.md, 500 emails."
            (tmp / "task" / "a.md").write_text("Beta on April 14, see EXP-112.", encoding="utf-8")
            line = B.measure({"task/a.md": old}, tmp)[0]
            self.assertIn("em dashes 1 -> 0", line)
            self.assertIn("facts missing: 500, docs/export-spec.md", line)
            (tmp / "task" / "a.md").write_text(old, encoding="utf-8")
            self.assertEqual(B.measure({"task/a.md": old}, tmp), ["task/a.md: unchanged"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
