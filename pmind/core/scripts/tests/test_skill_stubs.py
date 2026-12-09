"""Tests for core/scripts/skill_stubs.py, the project skill stubs in .claude/skills/.
Run: py -3 -m unittest scripts.tests.test_skill_stubs   (python3 on Mac and Linux)

PM_BRAIN_TEST_TMP, when set, is the folder the temp folders go under, and they are kept.
"""
import os, pathlib, shutil, subprocess, sys, tempfile, unittest

HERE = pathlib.Path(__file__).resolve().parent
ENGINE = HERE.parents[2]
KEEP = os.environ.get("PM_BRAIN_TEST_TMP")

SKILL = "---\nname: {name}\ndescription: >-\n  {desc}\n---\n\n# {name}\n"


class SkillStubsTest(unittest.TestCase):
    def setUp(self):
        self.root = pathlib.Path(tempfile.mkdtemp(dir=KEEP))
        if not KEEP:
            self.addCleanup(shutil.rmtree, self.root, True)
        (self.root / "core" / "scripts").mkdir(parents=True)
        for f in ("skill_stubs.py", "install.py"):
            shutil.copy2(ENGINE / "core" / "scripts" / f, self.root / "core" / "scripts" / f)
        self.skill("alpha", "Do alpha. Use for \"alpha\".")
        self.skill("beta", "Do beta.")
        (self.root / "core" / "skills" / "_learn.md").write_text("# learn\n")

    def skill(self, name, desc):
        d = self.root / "core" / "skills" / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "SKILL.md").write_text(SKILL.format(name=name, desc=desc), encoding="utf-8")

    def run_it(self, *args):
        r = subprocess.run([sys.executable, str(self.root / "core" / "scripts" / "skill_stubs.py"), *args],
                           capture_output=True, text=True, encoding="utf-8")
        return r.returncode, r.stdout + r.stderr

    def test_check_fails_until_written_then_passes(self):
        code, out = self.run_it("--check")
        self.assertEqual(code, 1, out)
        self.assertIn("add     .claude/skills/alpha/SKILL.md", out)
        self.assertFalse((self.root / ".claude").exists())  # --check writes nothing
        self.assertEqual(self.run_it()[0], 0)
        code, out = self.run_it("--check")
        self.assertEqual(code, 0, out)
        self.assertIn("2 skills, 0 stale", out)
        stub = (self.root / ".claude/skills/alpha/SKILL.md").read_text("utf-8")
        self.assertIn("name: alpha\n", stub)
        self.assertIn('Do alpha. Use for "alpha".', stub)
        self.assertIn("Read `core/skills/alpha/SKILL.md` in this brain and follow it", stub)
        self.assertIn("`core/skills/alpha/lessons.md`", stub)
        self.assertFalse((self.root / ".claude/skills/_learn").exists())

    def test_a_changed_description_or_a_removed_skill_is_drift(self):
        self.run_it()
        self.skill("alpha", "Do alpha better.")
        code, out = self.run_it("--check")
        self.assertEqual(code, 1)
        self.assertIn("update  .claude/skills/alpha/SKILL.md", out)
        shutil.rmtree(self.root / "core" / "skills" / "beta")
        mine = self.root / ".claude/skills/mine/SKILL.md"
        mine.parent.mkdir(parents=True)
        mine.write_text("---\nname: mine\n---\nmy own skill\n")
        code, out = self.run_it("--check")
        self.assertIn("remove  .claude/skills/beta/SKILL.md", out)
        self.assertNotIn("mine", out)  # a stub the script did not write is never touched
        self.run_it()
        self.assertFalse((self.root / ".claude/skills/beta").exists())
        self.assertTrue(mine.is_file())
        self.assertEqual(self.run_it("--check")[0], 0)

    def test_the_engine_stubs_are_current(self):
        r = subprocess.run([sys.executable, str(ENGINE / "core" / "scripts" / "skill_stubs.py"), "--check"],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stdout)


if __name__ == "__main__":
    unittest.main()
