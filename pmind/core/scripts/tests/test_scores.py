"""Tests for core/scripts/scores.py. Run: python3 -m unittest discover -s core/scripts/tests"""

from __future__ import annotations

import contextlib, io, json, shutil, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import scores as S  # noqa: E402

TODAY = "2026-12-17"


def row(cid, tiers):
    return {"id": cid, "tiers": tiers, "match": "pattern", "patterns": ["zzz"], "message": "m",
            "source": "test", "rule": "core/rules/a.md § A"}


def fire(date, check, mod="ship", answer="warn", detail=None):
    d = {"date": f"{date}T10:00:00.000Z", "machine": "M", "platform": "windows", "mod": mod, "check": check,
         "answer": answer}
    if detail:
        d["detail"] = detail
    return json.dumps(d)


PERSONAL = """# Personal

## Cadence settings

- Work week: Sunday to Thursday
{stale}

## Skill rules

| Skill | Kind | Rules folder | Checks file | Run log | Lessons file |
| --- | --- | --- | --- | --- | --- |
| save | none | none | | | `personal/lessons/save.md` |
| stress | essay | none | `personal/stress/checks/essay.md` | `personal/stress/runs.md` | |
| <skill> | <kind> | <folder> | <path> | <path> | <path> |
"""

LESSONS = """# Lessons: save

<!-- <date> | <step> | <what happened> | <rule it implies> | count N helpful H harmful M last YYYY-MM-DD [in skill] -->
<!--
2026-01-01 | 1 | inside a comment | not a lesson | count 9
-->

date | step | what happened | rule | count
2026-12-01 | 1 Route | old style seen twice | old rule twice | count 2
2026-12-02 | 2 Stage | new style hurt | harmful rule | count 1 helpful 1 harmful 2 last 2026-12-10
2026-12-03 | 3 Commit | new style good | promoted rule | count 3 helpful 3 harmful 0 last 2026-12-15 in skill
2026-08-01 | 1 Route | one old line | lonely rule | count 1
2026-12-04 | 1 Route | broken line with no count | nothing
2026-12-05 | 2 Stage | ready new style | ready rule | count 2 helpful 2 harmful 0 last 2026-12-16
"""


class ScoresTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = self.tmp / "brain"
        self.cdir = self.tmp / "claude"
        self.root.mkdir()
        self.cdir.mkdir()
        self.put("brain.config.json", json.dumps({
            "brainRoot": ".", "layers": {"person": "personal", "company": "company"},
            "rulesRoots": ["personal/rules"], "fires": {"dir": ".pm-brain/mod-fires"}}))
        self.put("checks.json", json.dumps({"checks": [
            row("em-dash", {"ship": "block"}), row("em-dash", {"reply": "block"}) | {"group": "reply"},
            row("slack-send", {"send": "block"}), row("never-words", {"ship": "warn"}),
            row("old-one", {"ship": "warn"})]}))
        self.put("personal/PERSONAL.md", PERSONAL.format(stale=""))
        self.put("company/COMPANY.md", "# Company\n\n## Skill rules\n\n| Skill | Kind | Rules folder | Checks file | Run log | Lessons file |\n| --- | --- | --- | --- | --- | --- |\n| <skill> | <kind> | <folder> | <path> | <path> | <path> |\n")
        self.settings({"context@pmind": True, "gate@pmind": False})

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def put(self, rel, text, root=None):
        p = (root or self.root) / rel
        p.parent.mkdir(exist_ok=True, parents=True)
        p.write_text(text, encoding="utf-8")
        return p

    def settings(self, plugins):
        self.put("settings.json", json.dumps({"enabledPlugins": plugins}), root=self.cdir)

    def run_main(self, *args):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            code = S.main([args[0], "--brain", str(self.root), "--claude-dir", str(self.cdir), "--today", TODAY, *args[1:]]
                          if args and args[0] in ("score", "prune") else list(args))
        return code, buf.getvalue()

    def score(self):
        b = S.Brain(self.root, S.dt.date.fromisoformat(TODAY), 3, self.cdir)
        return S.score(b)

    def find(self, res, section, start):
        hits = [i for i in res["sections"][section] if i["item"].startswith(start)]
        self.assertTrue(hits, f"{start} not in {section}: {[i['item'] for i in res['sections'][section]]}")
        return hits[0]

    # ---------- fire logs ----------

    def test_both_fire_dirs_read_and_identical_lines_counted_once(self):
        same = fire("2026-12-10", "em-dash")
        self.put(".pm-brain/mod-fires/2026-12.jsonl", same + "\n" + fire("2026-12-11", "em-dash", answer="block") + "\n")
        self.put("mod-fires/2026-12.jsonl", same + "\nnot json\n"
                 + json.dumps({"ts": "2026-12-12T00:00:00Z", "mod": "ship", "check": "em-dash", "result": "warn"}) + "\n",
                 root=self.cdir)
        res = self.score()
        self.assertEqual(res["fires"]["duplicates"], 1)
        self.assertEqual(res["fires"]["lines"], 3)
        self.assertEqual(res["skips"].get("fire lines"), 1)
        it = self.find(res, "Pattern checks", "em-dash")
        self.assertEqual(it["uses"], "3 (block 1, warn 2)")
        self.assertEqual(it["last"], "2026-12-12")

    def test_fire_files_before_the_window_are_not_read(self):
        self.put(".pm-brain/mod-fires/2026-08.jsonl", fire("2026-08-10", "em-dash") + "\n")
        self.assertEqual(self.score()["fires"]["files"], 0)

    # ---------- pattern checks ----------

    def test_check_verdicts(self):
        self.put(".pm-brain/mod-fires/2026-10.jsonl", fire("2026-10-01", "old-one") + "\n")
        self.put(".pm-brain/mod-fires/2026-12.jsonl", fire("2026-12-15", "em-dash") + "\n")
        res = self.score()
        self.assertEqual(self.find(res, "Pattern checks", "em-dash")["verdict"], "healthy")
        self.assertIn("reply", self.find(res, "Pattern checks", "em-dash")["item"])
        self.assertEqual(self.find(res, "Pattern checks", "old-one")["verdict"], "stale")
        self.assertEqual(self.find(res, "Pattern checks", "never-words")["verdict"], "unused")
        self.assertEqual(self.find(res, "Pattern checks", "slack-send")["verdict"], "not measured (tier not running)")

    def test_short_fire_log_is_not_measured_and_no_settings_is_unknown(self):
        self.put(".pm-brain/mod-fires/2026-12.jsonl", fire("2026-12-10", "em-dash") + "\n")
        (self.cdir / "settings.json").unlink()
        res = self.score()
        self.assertEqual(self.find(res, "Pattern checks", "never-words")["verdict"], "not measured (fire log covers 7 days)")
        self.assertTrue(self.find(res, "Pattern checks", "slack-send")["verdict"].startswith("not measured (mod state unknown"))
        self.assertFalse([i for s in S.SECTIONS for i in res["sections"][s] if "dead" in i["verdict"]])

    # ---------- rule files and items ----------

    def rules(self):
        self.put("personal/rules/a.md", "---\nloads_on: drafts/**\n---\n# A\n\n## M/one\n\nRecurred: 2026-11-01, 2026-11-05\n\n### Sub\n\nRecurred: 2026-11-09\n")
        self.put("personal/rules/b.md", "---\nloads_on: knowledge/**\n---\n# B\n")
        self.put("personal/rules/c.md", "---\nloads_on: index\n---\n# C\n")
        self.put("core/rules/d.md", "---\nloads_on: decisions/**\n---\n# D\n\n## M/two\n\nRecurred: 2026-12-01\nRecurred: 2026-12-02\n")
        self.put("personal/rules/archive/e.md", "---\nloads_on: x/**\n---\n")

    def test_rule_file_verdicts(self):
        self.rules()
        self.put(".pm-brain/mod-fires/2026-11.jsonl",
                 fire("2026-11-01", "loader", "context", "allow", "personal/rules/a.md") + "\n")
        self.put(".pm-brain/mod-fires/2026-12.jsonl",
                 fire("2026-12-16", "loader", "context", "allow", "personal/rules/a.md") + "\n")
        res = self.score()
        a = self.find(res, "Rule files", "personal/rules/a.md")
        self.assertEqual((a["uses"], a["last"], a["verdict"]), ("2", "2026-12-16", "healthy"))
        self.assertEqual(self.find(res, "Rule files", "personal/rules/b.md")["verdict"], "unused")
        self.assertIn("index or judgment only", self.find(res, "Rule files", "personal/rules/c.md")["verdict"])
        self.assertIn("outside the rules roots", self.find(res, "Rule files", "core/rules/d.md")["verdict"])
        self.assertFalse([i for i in res["sections"]["Rule files"] if "archive" in i["item"]])
        self.assertEqual(res["sections"]["Rule files"][0]["verdict"], "unused")  # worst first

    def test_rule_files_with_a_short_loader_log_or_context_off(self):
        self.rules()
        self.put(".pm-brain/mod-fires/2026-12.jsonl",
                 fire("2026-12-10", "loader", "context", "allow", "personal/rules/a.md") + "\n")
        res = self.score()
        self.assertEqual(self.find(res, "Rule files", "personal/rules/b.md")["verdict"], "not measured (loader log covers 7 days)")
        self.settings({"context@pmind": False})
        self.assertEqual(self.find(self.score(), "Rule files", "personal/rules/b.md")["verdict"], "not measured (tier not running)")

    def test_rule_items_from_recurred_lines(self):
        self.rules()
        res = self.score()
        one = self.find(res, "Rule items", "personal/rules/a.md § M/one")
        self.assertEqual((one["uses"], one["last"]), ("2 corrections", "2026-11-05"))
        self.assertEqual(self.find(res, "Rule items", "personal/rules/a.md § Sub")["uses"], "1 correction")
        self.assertEqual(self.find(res, "Rule items", "core/rules/d.md § M/two")["uses"], "2 corrections")

    # ---------- lessons ----------

    def test_lessons_both_formats_and_verdicts(self):
        self.put("personal/lessons/save.md", LESSONS)
        self.put("core/skills/demo/lessons.md", "# Lessons\n\n- a free bullet\n- another\n")
        res = self.score()
        rows = {i["item"].split(" ", 1)[1]: i for i in res["sections"]["Lessons"] if ":" in i["item"].split(" ")[0]}
        self.assertNotIn("not a lesson", rows)
        self.assertEqual((rows["old rule twice"]["helpful"], rows["old rule twice"]["harmful"]), ("", ""))
        self.assertEqual(rows["old rule twice"]["verdict"], "promote")
        self.assertEqual(rows["harmful rule"]["verdict"], "harmful")
        self.assertEqual(rows["promoted rule"]["verdict"], "healthy")
        self.assertEqual(rows["lonely rule"]["verdict"], "stale")
        self.assertEqual(rows["ready rule"]["verdict"], "promote")
        self.assertEqual(rows["ready rule"]["last"], "2026-12-16")
        self.assertEqual(res["skips"]["lesson lines"], 1)
        self.assertEqual(self.find(res, "Lessons", "core/skills/demo/lessons.md")["verdict"],
                         "not measured (unscored format, 2 bullets)")
        self.assertEqual(res["sections"]["Lessons"][0]["verdict"], "harmful")

    def test_lessons_stale_after_setting(self):
        self.put("personal/PERSONAL.md", PERSONAL.format(stale="- Prune stale after: 5 days"))
        self.put("personal/lessons/save.md", "2026-12-01 | 1 | x | used once long ago | count 1 helpful 1 harmful 0 last 2026-12-01\n")
        res = self.score()
        self.assertEqual(res["stale_days"], 5)
        self.assertEqual(res["sections"]["Lessons"][0]["verdict"], "stale")

    # ---------- stress ----------

    def test_stress_without_checks_field_counts_runs(self):
        self.put("personal/stress/runs.md", "<!-- 2026-01-01 | essay | x | sha256 a | pass | kept -->\n"
                 "2026-12-01 | essay | a | sha256 1 | pass | kept\n2026-12-02 | essay | b | sha256 2 | holes open 1 | owner call\n")
        it = self.find(self.score(), "Stress checks", "personal/stress/checks/essay.md (type essay")
        self.assertEqual((it["uses"], it["verdict"]), ("2 runs", "not measured (no checks field in 2 runs)"))

    def test_stress_checks_field_verdicts(self):
        self.put("personal/stress/checks/essay.md", "# Essay\n\n1. First check\n2. Second check\n3. Third check\n- T1. Template check\n")
        runs = [f"2026-12-0{d} | essay | a{d} | sha256 {d} | pass | kept | checks 1:dropped,2:kept" for d in range(1, 6)]
        runs.append("2026-12-06 | essay | bad | sha256 6 | pass | kept | checks 1:maybe")
        self.put("personal/stress/runs.md", "\n".join(runs) + "\n")
        res = self.score()
        self.assertEqual(self.find(res, "Stress checks", "personal/stress/checks/essay.md #1 ")["verdict"], "harmful")
        two = self.find(res, "Stress checks", "personal/stress/checks/essay.md #2 ")
        self.assertEqual((two["helpful"], two["harmful"], two["verdict"]), ("5", "0", "healthy"))
        self.assertEqual(self.find(res, "Stress checks", "personal/stress/checks/essay.md #3 ")["verdict"], "unused")
        self.assertEqual(self.find(res, "Stress checks", "personal/stress/checks/essay.md #T1")["verdict"], "unused")
        self.assertEqual(res["skips"]["stress checks fields"], 1)

    # ---------- commands ----------

    def snapshot(self):
        return {p.relative_to(self.tmp).as_posix(): (p.stat().st_size, p.stat().st_mtime_ns)
                for p in self.tmp.rglob("*") if p.is_file()}

    def test_score_writes_only_the_scoreboard(self):
        self.put("personal/lessons/save.md", LESSONS)
        before = self.snapshot()
        code, out = self.run_main("score")
        self.assertEqual(code, 0)
        after = self.snapshot()
        self.assertEqual(set(after) - set(before), {"brain/knowledge/org/scores.md"})
        self.assertEqual({k for k in before if before[k] != after.get(k)}, set())
        text = (self.root / S.SCORES_REL).read_text("utf-8")
        self.assertIn("Generated 2026-12-17 by `core/scripts/scores.py score`. Do not edit by hand", text)
        for s in S.SECTIONS:
            self.assertIn(f"## {s}\n", text)
        self.assertIn("| Item | Uses | Helpful | Harmful | Last used | Verdict |", text)
        self.assertNotIn("\u2014", text)

    def test_prune_writes_two_files_ranked(self):
        self.put("personal/lessons/save.md", LESSONS)
        self.rules()
        line = "Read the checks file in full before every stress run starts today"
        self.put("personal/rules/f.md", "# F\n\n- " + line + "\n")
        self.put("core/rules/g.md", "# G\n\n" + line + ".\n\nSee [missing](nowhere/missing.md).\n")
        self.put(".pm-brain/mod-fires/2026-10.jsonl",
                 fire("2026-10-02", "loader", "context", "allow", "personal/rules/a.md") + "\n")
        before = self.snapshot()
        code, out = self.run_main("prune")
        self.assertEqual(code, 0, out)
        after = self.snapshot()
        self.assertEqual(set(after) - set(before), {"brain/knowledge/org/scores.md", "brain/drafts/2026-12-17-prune.md"})
        self.assertEqual({k for k in before if before[k] != after.get(k)}, set())
        text = (self.root / "drafts/2026-12-17-prune.md").read_text("utf-8")
        items = [l for l in text.split("\n") if l[:1].isdigit()]
        kinds = [l.split(". ", 1)[1].split(":")[0] for l in items]
        order = ["harmful", "stale", "unused", "near-duplicate", "dead cite", "promote"]
        self.assertEqual(kinds, sorted(kinds, key=order.index), kinds)
        for k in order:
            self.assertIn(k, kinds)
        self.assertTrue(all(l.count(" | ") == 2 for l in items), items)
        self.assertIn("merge into core/rules/g.md; personal/rules/f.md points to it", text)
        self.assertIn("nowhere/missing.md | fix cite", text)
        self.assertIn("promote into step 1 Route", text)
        self.assertTrue(text.rstrip().endswith(S.ENDING))

    def test_check_mode(self):
        self.assertEqual(self.run_main("score", "--check")[0], 1)
        self.put(S.SCORES_REL, "# Scores\n\nGenerated 2026-12-01 by x\n")
        self.assertEqual(self.run_main("score", "--check")[0], 0)
        self.put(S.SCORES_REL, "# Scores\n\nGenerated 2026-11-01 by x\n")
        self.assertEqual(self.run_main("score", "--check")[0], 1)
        self.assertEqual(self.run_main("score", "--check", "--today", "2026-11-20")[0], 0)

    def test_bad_args_exit_2(self):
        self.assertEqual(self.run_main("nope")[0], 2)
        self.assertEqual(self.run_main("score", "--today", "2026-13-40")[0], 2)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(S.main(["score", "--brain", str(self.tmp / "missing")]), 2)
        self.assertEqual(self.run_main("score", "--months", "x")[0], 2)


if __name__ == "__main__":
    unittest.main()
