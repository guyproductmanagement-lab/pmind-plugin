"""Tests for core/scripts/deslop.py's command line and its banlist flag. Run: python3 -m unittest discover -s core/scripts/tests

The file is never rewritten without --write; --help prints usage; the AGENTS.md banlist words are flagged.
"""
import os, pathlib, shutil, subprocess, sys, tempfile, unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import deslop as D  # noqa: E402

DESLOP = str(HERE.parent / "deslop.py")
AUDIT_LINE = ("It is important to note that we leverage a seamless, cutting-edge sync "
              "to delve into synergy in order to ship.\n")


def run(*args, cwd):
    env = {k: v for k, v in os.environ.items() if k not in ("PM_BRAIN_CONFIG", "BRAIN_CONFIG")}
    env.update(HOME=str(cwd), USERPROFILE=str(cwd), PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, DESLOP, *map(str, args)], env=env, capture_output=True,
                       text=True, encoding="utf-8", cwd=cwd)
    return r.returncode, r.stdout, r.stderr


class DeslopCliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="pm-brain-deslop-"))
        self.f = self.tmp / "a.md"
        self.f.write_text(AUDIT_LINE, encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_help_exits_0_with_usage(self):
        for flag in ("--help", "-h"):
            code, out, err = run(flag, cwd=self.tmp)
            self.assertEqual(code, 0, err)
            self.assertIn("Usage:", out)
            self.assertIn("--write", out)

    def test_default_never_rewrites_the_file(self):
        code, _out, err = run(self.f, cwd=self.tmp)
        self.assertEqual(self.f.read_text("utf-8"), AUDIT_LINE)
        self.assertEqual(code, 1)
        self.assertIn("not written", err)

    def test_write_rewrites_in_place(self):
        for flag in ("--write", "--in-place"):
            self.f.write_text(AUDIT_LINE, encoding="utf-8")
            run(flag, self.f, cwd=self.tmp)
            self.assertNotIn("in order to", self.f.read_text("utf-8"))

    def test_check_and_write_conflict(self):
        code, _out, _err = run("--check", "--write", self.f, cwd=self.tmp)
        self.assertEqual(code, 2)
        self.assertEqual(self.f.read_text("utf-8"), AUDIT_LINE)

    def test_audit_line_flags_every_banlist_word(self):
        _new, _applied, flags, _skipped = D.deslop(AUDIT_LINE)
        detail = " ".join(d for name, _l, _e, d in flags if name == "banlist-word").lower()
        for word in ("important to note", "leverage", "seamless", "cutting-edge", "delve", "synergy"):
            self.assertIn(word, detail)

    def test_noun_leverage_and_code_are_not_flagged(self):
        for text in ("Order the backlog by leverage, then by cost.\n",
                     "The flag is `seamless_sync`.\n",
                     "```\ndelve\n```\n"):
            _new, _a, flags, _s = D.deslop(text)
            self.assertFalse([f for f in flags if f[0] == "banlist-word"], text)


if __name__ == "__main__":
    unittest.main()
