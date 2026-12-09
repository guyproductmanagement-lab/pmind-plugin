"""Tests for core/scripts/install.py. Run: python3 -m unittest discover -s core/scripts/tests

Every test works in temp folders, with a temp home for ~/.claude; never on the repo or the real home.
"""
import json
import os
import pathlib
import re
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _fixture import ENGINE, EXCLUDED, make_engine, read, run, template, write  # noqa: E402


class InstallTest(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="pm-brain-install-"))
        self.engine = make_engine(self.tmp / "engine")
        self.brain = self.tmp / "brain"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def install(self, *extra):
        return run("install.py", self.brain, "--engine", self.engine, *extra)

    def test_copies_only_what_a_brain_needs(self):
        code, out, err = self.install("--no-start")
        self.assertEqual(code, 0, err)
        for rel in ["CLAUDE.md", "INDEX.md", "core/VERSION", "core/rules/a.md", "core/skills/stress/SKILL.md",
                    "core/installer/questions.json", "core/installer/manifest.json", "core/scripts/start.py", "core/evals/run_evals.py"]:
            self.assertTrue((self.brain / rel).is_file(), rel)
        for rel in EXCLUDED:
            self.assertFalse((self.brain / rel).exists(), rel)
        self.assertIn("Next steps", out)
        self.assertIn("it loads by itself", out)  # no /load to type; --claude-home is optional
        self.assertNotIn("run /load", out)

    def test_writes_install_record(self):
        self.install("--no-start")
        state = json.loads(read(self.brain / ".pm-brain/install.json"))
        self.assertEqual(state["engine_version"], "0.1.0")
        for rel in ("AGENTS.md", "CLAUDE.md", "GEMINI.md"):  # engine-owned: upgrade.py updates them
            self.assertIn(rel, state["files"])
        self.assertIn("company/COMPANY.md", state["seeds"])
        self.assertIn("core/skills/stress/lessons.md", state["seeds"])
        self.assertNotIn("core/skills/stress/lessons.md", state["files"])
        self.assertIn("backups/", read(self.brain / ".pm-brain/.gitignore"))

    def test_runs_start_with_answers(self):
        answers = self.tmp / "a.json"
        write(answers, json.dumps({"company.name": "Acme Notes", "me.name": "Sam"}))
        code, out, err = self.install("--answers", answers)
        self.assertEqual(code, 0, err + out)
        self.assertIn("- Name: Acme Notes", read(self.brain / "company/COMPANY.md"))
        self.assertIn("Acme Notes", read(self.brain / "company/leak-terms.txt"))
        self.assertIn("now running the setup interview, core/scripts/start.py, once", out)
        self.assertIn("--no-start", out)
        self.assertIn("the setup interview ran", out)

    def test_no_start_says_how_to_run_it_later(self):
        code, out, err = self.install("--no-start")
        self.assertEqual(code, 0, err)
        self.assertIn("no setup interview (--no-start)", out)
        self.assertNotIn("now running the setup interview", out)

    def test_force_backs_up_every_file_it_replaces(self):
        self.install("--no-start")
        write(self.brain / "company/COMPANY.md", "# Company config\n\nmine\n")
        write(self.brain / "CLAUDE.md", "# my CLAUDE.md\n")
        first = json.loads(read(self.brain / ".pm-brain/install.json"))
        code, out, err = self.install("--no-start", "--force")
        self.assertEqual(code, 0, err)
        self.assertIn("already a brain", out)
        self.assertIn("upgrade.py", out)
        backups = self.brain / ".pm-brain/backups"
        self.assertEqual(read(next(backups.rglob("COMPANY.md"))), "# Company config\n\nmine\n")
        self.assertEqual(read(next(backups.rglob("CLAUDE.md"))), "# my CLAUDE.md\n")
        self.assertEqual(len(list(backups.rglob("install.json"))), 1)
        self.assertNotIn("mine", read(self.brain / "company/COMPANY.md"))
        state = json.loads(read(self.brain / ".pm-brain/install.json"))
        self.assertEqual(state["history"][0], first["history"][0])
        self.assertEqual(state["history"][-1]["action"], "install --force")

    def test_force_dry_run_names_the_backup_and_writes_nothing(self):
        self.install("--no-start")
        write(self.brain / "CLAUDE.md", "# my CLAUDE.md\n")
        code, out, _ = self.install("--no-start", "--force", "--dry-run")
        self.assertEqual(code, 0)
        self.assertIn("each is first copied to", out)
        self.assertFalse((self.brain / ".pm-brain/backups").exists())
        self.assertEqual(read(self.brain / "CLAUDE.md"), "# my CLAUDE.md\n")

    def test_stress_run_log_and_checks_are_owner_owned(self):
        self.install("--no-start")
        state = json.loads(read(self.brain / ".pm-brain/install.json"))
        for rel in ["core/skills/stress/runs.md", "core/skills/stress/checks/reader.md"]:
            self.assertIn(rel, state["seeds"])
            self.assertNotIn(rel, state["files"])

    def test_dry_run_writes_nothing(self):
        code, out, _ = self.install("--dry-run")
        self.assertEqual(code, 0)
        self.assertIn("Dry run", out)
        self.assertFalse(self.brain.exists())

    def test_refuses_to_overwrite(self):
        write(self.brain / "CLAUDE.md", "mine\n")
        code, _, err = self.install("--no-start")
        self.assertEqual(code, 2)
        self.assertIn("CLAUDE.md", err)
        self.assertEqual(read(self.brain / "CLAUDE.md"), "mine\n")

    def test_keeps_documents_to_migrate(self):
        write(self.brain / "old-spec.md", "spec\n")
        code, _, err = self.install("--no-start")
        self.assertEqual(code, 0, err)
        self.assertEqual(read(self.brain / "old-spec.md"), "spec\n")

    def test_target_inside_engine_is_refused(self):
        code, _, err = run("install.py", self.engine / "nested", "--engine", self.engine, "--no-start")
        self.assertEqual(code, 2)

    def test_real_engine_copy_leaves_out_engine_only_files(self):
        code, out, err = run("install.py", self.brain, "--dry-run")
        self.assertEqual(code, 0, err)
        tops = set(re.findall(r"^  (\S+)\s+\d+$", out, re.M))
        for top in ["examples", "mods", ".github", ".claude-plugin", "CONTRIBUTING.md", ".git"]:
            self.assertNotIn(top, tops)
        for top in ["AGENTS.md", ".claude", "core", "company"]:
            self.assertIn(top, tops)


class ClaudeHomeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="pm-brain-home-"))
        engine = make_engine(self.tmp / "engine")
        self.brain = self.tmp / "brain"
        run("install.py", self.brain, "--engine", engine, "--no-start")
        self.home = self.tmp / "home"
        self.claude = self.home / ".claude"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def raw_install(self, *extra):
        return run("install.py", "--claude-home", "--brain", self.brain, "--home", self.home, *extra)

    def home_install(self, *extra):
        return self.raw_install("--yes", *extra)

    def consent(self):
        f = self.brain / ".pm-brain/claude-home-consent"
        return json.loads(read(f)) if f.is_file() else None

    def test_no_consent_exits_3_lists_and_writes_nothing(self):
        code, out, err = self.raw_install()
        self.assertEqual(code, 3, err)
        self.assertIn("needs your yes", out)
        for rel in ["commands/load.md", "skills/stress/SKILL.md", "pm-brain-root", "pm-brain-installs.json"]:
            self.assertIn(rel, out)
        self.assertIn("--yes", out)
        self.assertFalse(self.claude.exists())
        self.assertIsNone(self.consent())

    def test_brain_with_only_agents_md_is_a_brain(self):
        (self.brain / "CLAUDE.md").unlink()
        code, out, err = self.raw_install("--yes")
        self.assertEqual(code, 0, err)
        (self.brain / "AGENTS.md").unlink()
        code, out, err = self.raw_install("--yes")
        self.assertEqual(code, 2)
        self.assertIn("no AGENTS.md or CLAUDE.md", err)

    def test_yes_writes_and_records_consent(self):
        code, out, err = self.raw_install("--yes")
        self.assertEqual(code, 0, err)
        self.assertTrue((self.claude / "commands/load.md").is_file())
        self.assertEqual(self.consent()["answer"], "yes")

    def test_consent_on_record_writes_without_yes(self):
        self.raw_install("--yes")
        write(self.brain / ".claude/commands/load.md", "# /load v2\n")
        code, out, err = self.raw_install()
        self.assertEqual(code, 0, err)
        self.assertRegex(out, r"update\s+commands/load.md")
        self.assertEqual(read(self.claude / "commands/load.md"), "# /load v2\n")

    def test_dry_run_unaffected_by_consent(self):
        code, out, _ = self.raw_install("--dry-run")
        self.assertEqual(code, 0)
        self.assertRegex(out, r"add\s+commands/load.md")
        self.assertIn("a real run asks first", out)
        self.assertFalse(self.claude.exists())
        self.assertIsNone(self.consent())
        code, _, _ = self.raw_install("--dry-run", "--yes")
        self.assertEqual(code, 0)
        self.assertFalse(self.claude.exists())
        self.assertIsNone(self.consent())

    def test_no_is_recorded_and_not_asked_again_until_ask(self):
        code, out, _ = self.raw_install("--no")
        self.assertEqual(code, 0)
        self.assertEqual(self.consent()["answer"], "no")
        code, out, _ = self.raw_install()
        self.assertEqual(code, 0)
        self.assertIn("said no", out)
        self.assertFalse(self.claude.exists())
        code, out, _ = self.raw_install("--ask")
        self.assertEqual(code, 3)
        self.assertFalse(self.claude.exists())
        code, _, err = self.raw_install("--yes")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.consent()["answer"], "yes")

    def test_uninstall_clears_the_yes(self):
        self.raw_install("--yes")
        code, out, _ = run("uninstall.py", "--brain", self.brain, "--home", self.home)
        self.assertEqual(code, 0)
        self.assertIsNone(self.consent())
        self.assertIn("the next install.py --claude-home asks", out)
        self.assertNotIn("next /load", out)
        code, _, _ = self.raw_install()
        self.assertEqual(code, 3)

    def test_yes_and_no_together_is_an_error(self):
        code, _, _ = self.raw_install("--yes", "--no")
        self.assertEqual(code, 2)
        self.assertFalse(self.claude.exists())

    def test_copies_commands_skill_stubs_and_pointer_and_records_them(self):
        code, out, err = self.home_install()
        self.assertEqual(code, 0, err)
        for rel in ["commands/load.md", "commands/save.md", "commands/deslop.md", "commands/gates.md",
                    "skills/stress/SKILL.md", "skills/notes/SKILL.md"]:
            self.assertTrue((self.claude / rel).is_file(), rel)
        self.assertFalse((self.claude / "commands/selftest.md").exists())
        self.assertFalse((self.claude / "skills/_learn.md").exists())
        self.assertEqual(read(self.claude / "pm-brain-root").strip(), str(self.brain.resolve()))
        rec = json.loads(read(self.claude / "pm-brain-installs.json"))
        items = rec["brains"][self.brain.resolve().as_posix()]["items"]
        self.assertEqual(set(items), {"commands/load.md", "commands/save.md", "commands/deslop.md", "commands/gates.md",
                                      "skills/stress/SKILL.md", "skills/notes/SKILL.md", "pm-brain-root"})

    def test_skills_are_stubs_that_point_at_the_brain_copy(self):
        self.home_install()
        self.assertEqual(sorted(p.name for p in (self.claude / "skills/notes").iterdir()), ["SKILL.md"])
        text = read(self.claude / "skills/notes/SKILL.md")
        self.assertTrue(text.startswith("---\nname: notes\ndescription: >-\n"), text)
        src = (self.brain / "core/skills/notes").resolve().as_posix()
        self.assertIn(f"Read `{src}/SKILL.md` on disk and follow it.", text)
        self.assertIn(f"Log lessons in `{src}/lessons.md`", text)
        self.assertLess(len(text.splitlines()), 10)

    def test_full_copy_from_an_earlier_install_becomes_a_stub(self):
        self.home_install()
        key = self.brain.resolve().as_posix()
        rec_path = self.claude / "pm-brain-installs.json"
        mod = load_install()
        for name, edit in [("notes", False), ("stress", True)]:
            folder = self.claude / "skills" / name
            shutil.rmtree(folder)
            shutil.copytree(self.brain / "core" / "skills" / name, folder)
            rec = json.loads(read(rec_path))
            items = rec["brains"][key]["items"]
            items.pop(f"skills/{name}/SKILL.md")
            items[f"skills/{name}"] = {"kind": "dir", "sha256": mod.digest_dir(folder)}
            write(rec_path, json.dumps(rec))
            if edit:
                write(folder / "lessons.md", "- a lesson logged in the copy\n")
        code, out, err = self.home_install()
        self.assertEqual(code, 0, err)
        self.assertRegex(out, r"migrate\s+skills/notes/SKILL.md")
        self.assertRegex(out, r"migrate\s+skills/stress/SKILL.md.*backed up")
        for name in ["notes", "stress"]:
            self.assertEqual([p.name for p in (self.claude / "skills" / name).iterdir()], ["SKILL.md"])
            self.assertIn("on disk and follow it", read(self.claude / "skills" / name / "SKILL.md"))
        kept = list((self.claude / "pm-brain-backups").rglob("stress/lessons.md"))
        self.assertEqual([read(k) for k in kept], ["- a lesson logged in the copy\n"])
        self.assertFalse(list((self.claude / "pm-brain-backups").rglob("notes")))
        items = json.loads(read(rec_path))["brains"][key]["items"]
        self.assertNotIn("skills/notes", items)
        self.assertNotIn("skills/stress", items)
        self.assertEqual(items["skills/notes/SKILL.md"]["kind"], "file")
        code, out, _ = self.home_install()
        self.assertIn("everything current", out)
        code, out, _ = run("uninstall.py", "--brain", self.brain, "--home", self.home)
        self.assertEqual(code, 0)
        self.assertFalse((self.claude / "skills/notes/SKILL.md").exists())

    def test_brain_skill_change_updates_its_stub(self):
        self.home_install()
        write(self.brain / "core/skills/notes/SKILL.md", "---\nname: notes\ndescription: Take better notes.\n---\n")
        code, out, _ = self.home_install()
        self.assertRegex(out, r"update\s+skills/notes/SKILL.md")
        self.assertIn("Take better notes.", read(self.claude / "skills/notes/SKILL.md"))

    def test_dry_run_writes_nothing(self):
        code, out, _ = self.home_install("--dry-run")
        self.assertEqual(code, 0)
        self.assertFalse(self.claude.exists())

    def test_never_overwrites_a_file_it_did_not_write(self):
        write(self.claude / "skills/notes/SKILL.md", "my own notes skill\n")
        code, out, _ = self.home_install()
        self.assertEqual(code, 0)
        self.assertRegex(out, r"skip\s+skills/notes/SKILL.md")
        self.assertEqual(read(self.claude / "skills/notes/SKILL.md"), "my own notes skill\n")
        rec = json.loads(read(self.claude / "pm-brain-installs.json"))
        self.assertNotIn("skills/notes/SKILL.md", rec["brains"][self.brain.resolve().as_posix()]["items"])

    def test_identical_file_is_adopted_and_kept_on_uninstall(self):
        write(self.claude / "commands/save.md", read(self.brain / ".claude/commands/save.md"))
        code, out, _ = self.home_install()
        self.assertRegex(out, r"adopt\s+commands/save.md")
        rec = json.loads(read(self.claude / "pm-brain-installs.json"))
        self.assertTrue(rec["brains"][self.brain.resolve().as_posix()]["items"]["commands/save.md"]["adopted"])
        code, out, _ = run("uninstall.py", "--brain", self.brain, "--home", self.home)
        self.assertEqual(code, 0)
        self.assertTrue((self.claude / "commands/save.md").is_file())
        self.assertFalse((self.claude / "commands/load.md").exists())

    def test_force_backs_up_then_replaces(self):
        write(self.claude / "skills/notes/SKILL.md", "my own notes skill\n")
        self.home_install("--force")
        self.assertIn("name: notes", read(self.claude / "skills/notes/SKILL.md"))
        backups = list((self.claude / "pm-brain-backups").rglob("SKILL.md"))
        self.assertEqual([read(b) for b in backups], ["my own notes skill\n"])

    def test_second_run_updates_changed_brain_copy(self):
        self.home_install()
        write(self.brain / ".claude/commands/load.md", "# /load v2\n")
        code, out, _ = self.home_install()
        self.assertRegex(out, r"update\s+commands/load.md")
        self.assertEqual(read(self.claude / "commands/load.md"), "# /load v2\n")
        code, out, _ = self.home_install()
        self.assertIn("everything current", out)


TRIGGERS = """# Config

## Skill triggers

| Skill | Extra trigger words |
| --- | --- |
| <skill> | <"word", "word"> |
| stress | {words} |

## After that
| stress | "not a trigger row" |
"""


class SkillStubTest(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="pm-brain-stubs-"))
        self.engine = self.tmp / "engine"
        write(self.engine / "core/VERSION", "0.1.0\n")
        write(self.engine / "core/skills/stress/SKILL.md",
              "---\nname: stress\ndescription: >-\n  Stress-test an artifact.\n  Use for \"stress test\".\n---\n# Stress\n")
        write(self.engine / "core/skills/notes/SKILL.md", "---\nname: notes\ndescription: Take notes.\n---\n# Notes\n")
        write(self.engine / "core/skills/_learn.md", "# Learn\n")
        self.brain = self.tmp / "brain"
        write(self.brain / "company/COMPANY.md", TRIGGERS.format(words='"review deck" (from old/skill.md)'))
        write(self.brain / "person/PERSONAL.md", TRIGGERS.format(words='"adversarail"'))
        self.home = self.tmp / "home"
        self.claude = self.home / ".claude"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def stubs(self, *extra):
        return run("install.py", "--engine", self.engine, "--brain", self.brain, "--home", self.home, *extra)

    def items(self):
        rec = json.loads(read(self.claude / "pm-brain-installs.json"))
        return rec["brains"][self.brain.resolve().as_posix()]["items"]

    def test_writes_a_stub_per_skill_with_triggers_and_records_it(self):
        code, out, err = self.stubs()
        self.assertEqual(code, 0, err + out)
        text = read(self.claude / "skills/stress/SKILL.md")
        self.assertIn("name: stress\n", text)
        self.assertIn('Stress-test an artifact. Use for "stress test". Also use for: "review deck", "adversarail".',
                      text)
        self.assertNotIn("from old", text)
        self.assertNotIn("not a trigger row", text)
        self.assertNotIn("<skill>", text)
        body = text.split("---\n", 2)[2].strip().splitlines()
        self.assertEqual(body, [f"Read `{(self.engine / 'core/skills/stress/SKILL.md').resolve().as_posix()}` "
                                "on disk and follow it."])
        notes = read(self.claude / "skills/notes/SKILL.md")
        self.assertIn("  Take notes.\n", notes)
        self.assertNotIn("Also use for", notes)
        self.assertFalse((self.claude / "skills/_learn.md").exists())
        items = self.items()
        self.assertEqual(set(items), {"skills/stress/SKILL.md", "skills/notes/SKILL.md"})
        self.assertTrue(items["skills/stress/SKILL.md"]["stub"])
        self.assertEqual(items["skills/stress/SKILL.md"]["version"], "0.1.0")
        code, out, _ = self.stubs()
        self.assertIn("everything current", out)

    def test_reads_the_personal_folder_too(self):
        shutil.rmtree(self.brain / "person")
        (self.brain / "company/COMPANY.md").unlink()
        write(self.brain / "personal/PERSONAL.md", TRIGGERS.format(words='"stres"'))
        self.stubs()
        self.assertIn('Also use for: "stres".', read(self.claude / "skills/stress/SKILL.md"))

    def test_dry_run_writes_nothing(self):
        code, out, _ = self.stubs("--dry-run")
        self.assertEqual(code, 0)
        self.assertRegex(out, r"add\s+skills/stress/SKILL.md")
        self.assertFalse(self.claude.exists())

    def test_never_overwrites_a_file_it_did_not_write(self):
        write(self.claude / "skills/notes/SKILL.md", "my own notes skill\n")
        code, out, _ = self.stubs()
        self.assertEqual(code, 0)
        self.assertRegex(out, r"skip\s+skills/notes/SKILL.md")
        self.assertEqual(read(self.claude / "skills/notes/SKILL.md"), "my own notes skill\n")
        self.assertNotIn("skills/notes/SKILL.md", self.items())

    def test_leaves_an_edited_stub_alone(self):
        self.stubs()
        write(self.claude / "skills/notes/SKILL.md", "edited\n")
        write(self.engine / "core/skills/notes/SKILL.md", "---\nname: notes\ndescription: New.\n---\n")
        code, out, _ = self.stubs()
        self.assertRegex(out, r"skip\s+skills/notes/SKILL.md\s+\(edited")
        self.assertEqual(read(self.claude / "skills/notes/SKILL.md"), "edited\n")

    def test_rewrites_when_description_changes(self):
        self.stubs()
        write(self.engine / "core/skills/notes/SKILL.md", "---\nname: notes\ndescription: Take better notes.\n---\n")
        code, out, _ = self.stubs()
        self.assertRegex(out, r"update\s+skills/notes/SKILL.md")
        self.assertIn("Take better notes.", read(self.claude / "skills/notes/SKILL.md"))
        self.assertEqual(self.items()["skills/notes/SKILL.md"]["description"], "Take better notes.")

    def test_rewrites_when_version_changes(self):
        self.stubs()
        write(self.engine / "core/VERSION", "0.2.0\n")
        code, out, _ = self.stubs()
        self.assertRegex(out, r"update\s+skills/notes/SKILL.md")
        self.assertRegex(out, r"update\s+skills/stress/SKILL.md")
        self.assertEqual(self.items()["skills/notes/SKILL.md"]["version"], "0.2.0")
        write(self.engine / "core/skills/notes/SKILL.md", "---\nname: notes\nversion: 3\ndescription: Take notes.\n---\n")
        code, out, _ = self.stubs()
        self.assertRegex(out, r"update\s+skills/notes/SKILL.md")
        self.assertNotRegex(out, r"update\s+skills/stress")
        self.assertEqual(self.items()["skills/notes/SKILL.md"]["version"], "3")

    def test_uninstall_removes_the_stubs(self):
        self.stubs()
        code, out, _ = run("uninstall.py", "--brain", self.brain, "--home", self.home)
        self.assertEqual(code, 0, out)
        self.assertFalse((self.claude / "skills/stress/SKILL.md").exists())
        self.assertFalse((self.claude / "skills/notes/SKILL.md").exists())

    def add_layer_skills(self, root="."):
        write(self.brain / f"{root}/company/skills/venue-brief/SKILL.md",
              "---\nname: venue-brief\ndescription: >-\n  Send the venue brief.\n---\n# V\n")
        write(self.brain / f"{root}/person/skills/menu-sync/SKILL.md",
              "---\nname: menu-sync\ndescription: Sync the menu.\n---\n# menu-sync\n")
        write(self.brain / f"{root}/person/skills/_notes.md", "# not a skill\n")
        write(self.brain / f"{root}/person/skills/empty/README.md", "# no SKILL.md\n")
        rows = TRIGGERS.replace("| stress | {words} |", "| venue-brief | \"brief the venue team\" |\n| menu-sync | {words} |")
        write(self.brain / f"{root}/company/COMPANY.md", rows.format(words='"x"'))
        write(self.brain / f"{root}/person/PERSONAL.md", rows.format(words='"menusync" (from a/b.md)'))

    def test_layer_skills_get_stubs_that_point_at_the_brain_copy(self):
        self.add_layer_skills()
        code, out, err = self.stubs()
        self.assertEqual(code, 0, err + out)
        for name, rel, want in [("venue-brief", "company/skills/venue-brief/SKILL.md",
                                 'Send the venue brief. Also use for: "brief the venue team".'),
                                ("menu-sync", "person/skills/menu-sync/SKILL.md",
                                 'Sync the menu. Also use for: "x", "menusync".')]:
            text = read(self.claude / f"skills/{name}/SKILL.md")
            self.assertIn(f"name: {name}\n", text)
            self.assertIn(want, text)
            self.assertNotIn("from a/b", text)
            self.assertTrue(text.endswith(f"Read `{(self.brain / rel).resolve().as_posix()}` on disk and follow it.\n"))
            self.assertEqual(self.items()[f"skills/{name}/SKILL.md"]["source"], (self.brain / rel).resolve().as_posix())
            self.assertEqual(self.items()[f"skills/{name}/SKILL.md"]["version"], "")
        self.assertEqual(set(self.items()), {"skills/stress/SKILL.md", "skills/notes/SKILL.md",
                                             "skills/venue-brief/SKILL.md", "skills/menu-sync/SKILL.md"})
        self.assertFalse((self.claude / "skills/empty").exists())
        self.assertFalse((self.claude / "skills/_notes.md").exists())
        before = {p: p.read_bytes() for p in self.claude.rglob("SKILL.md")}
        code, out, _ = self.stubs()
        self.assertIn("everything current", out)
        self.assertEqual({p: p.read_bytes() for p in self.claude.rglob("SKILL.md")}, before)

    def test_layers_come_from_brain_config(self):
        write(self.brain / "elsewhere/co/skills/venue-brief/SKILL.md",
              "---\nname: venue-brief\ndescription: From the config layer.\n---\n")
        write(self.brain / "brain.config.json", json.dumps({"layers": {"company": "elsewhere/co"}}))
        write(self.brain / "company/skills/ignored/SKILL.md", "---\nname: ignored\ndescription: No.\n---\n")
        self.stubs()
        self.assertIn("From the config layer.", read(self.claude / "skills/venue-brief/SKILL.md"))
        self.assertFalse((self.claude / "skills/ignored").exists())

    def test_brain_skill_wins_over_engine_skill_of_the_same_name(self):
        write(self.brain / "company/skills/notes/SKILL.md", "---\nname: notes\ndescription: Company notes.\n---\n")
        write(self.brain / "person/skills/notes/SKILL.md", "---\nname: notes\ndescription: My notes.\n---\n")
        self.stubs()
        text = read(self.claude / "skills/notes/SKILL.md")
        self.assertIn("My notes.", text)
        self.assertIn((self.brain / "person/skills/notes/SKILL.md").resolve().as_posix(), text)

    def test_moving_a_skill_into_the_brain_rewrites_its_stub(self):
        self.stubs()
        write(self.brain / "person/skills/notes/SKILL.md", "---\nname: notes\ndescription: Take notes.\n---\n")
        code, out, _ = self.stubs()
        self.assertRegex(out, r"update\s+skills/notes/SKILL.md")
        self.assertIn("person/skills/notes/SKILL.md", read(self.claude / "skills/notes/SKILL.md"))

    def test_real_engine_and_brain(self):
        """Opt in with PM_BRAIN_TEST_BRAIN=<a brain>: one stub per engine skill and per layer skill, on a temp home."""
        brain = os.environ.get("PM_BRAIN_TEST_BRAIN")
        if not brain:
            self.skipTest("set PM_BRAIN_TEST_BRAIN to a brain to run this on it")
        brain = pathlib.Path(brain).resolve()
        code, out, err = run("install.py", "--engine", ENGINE, "--brain", brain, "--home", self.home)
        self.assertEqual(code, 0, err + out)
        mod = load_install()
        want = {d.name for d in mod.engine_skills(ENGINE)} | set(mod.brain_skills(brain))
        self.assertTrue(mod.brain_skills(brain), "the brain has no layer skills")
        got = {p.parent.name for p in (self.claude / "skills").glob("*/SKILL.md")}
        self.assertEqual(got, want)
        for p in (self.claude / "skills").glob("*/SKILL.md"):
            path = re.search(r"^Read `([^`]+)` on disk", read(p), re.M).group(1)
            self.assertTrue(pathlib.Path(path).is_file(), path)
        before = {p: p.read_bytes() for p in self.claude.rglob("SKILL.md")}
        code, out, _ = run("install.py", "--engine", ENGINE, "--brain", brain, "--home", self.home)
        self.assertIn("everything current", out)
        self.assertEqual({p: p.read_bytes() for p in self.claude.rglob("SKILL.md")}, before)
        print(f"\nreal run: {len(got)} stubs: {', '.join(sorted(got))}", file=sys.stderr)


class PointerTest(unittest.TestCase):
    """install.py --brain <path> --home <temp>: ~/.claude/pm-brain.json, the config pointer."""

    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="pm-brain-pointer-"))
        self.brain = self.tmp / "brain"
        write(self.brain / "layers" / "brain.config.json", '{"brainRoot": ".."}\n')
        self.config = (self.brain / "layers" / "brain.config.json").resolve()
        self.home = self.tmp / "home"
        self.pointer = self.home / ".claude" / "pm-brain.json"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def install(self, *extra):
        return run("install.py", "--brain", self.brain, "--home", self.home, *extra)

    def items(self):
        rec = json.loads(read(self.home / ".claude" / "pm-brain-installs.json"))
        return rec["brains"][self.brain.resolve().as_posix()]["items"]

    def test_writes_and_records_the_pointer(self):
        code, out, err = self.install("--config", "layers/brain.config.json")
        self.assertEqual(code, 0, out + err)
        self.assertEqual(json.loads(read(self.pointer)), {"brainConfig": self.config.as_posix()})
        self.assertEqual(self.items()["pm-brain.json"]["target"], self.config.as_posix())
        code, out, _ = self.install("--config", "layers/brain.config.json")
        self.assertEqual(code, 0)
        self.assertIn("current", out, "a second run rewrites nothing")

    def test_missing_config_is_refused(self):
        code, _out, err = self.install()
        self.assertEqual(code, 2)
        self.assertIn("not found", err)
        self.assertFalse(self.pointer.exists())

    def test_dry_run_writes_nothing(self):
        code, out, _ = self.install("--config", "layers/brain.config.json", "--dry-run")
        self.assertEqual(code, 0)
        self.assertFalse(self.pointer.exists())

    def test_other_brain_pointer_left_alone_then_force_backs_it_up(self):
        write(self.pointer, '{"brainConfig": "/elsewhere/brain.config.json"}\n')
        code, out, _ = self.install("--config", "layers/brain.config.json")
        self.assertEqual(code, 1)
        self.assertIn("/elsewhere", read(self.pointer))
        code, out, _ = self.install("--config", "layers/brain.config.json", "--force")
        self.assertEqual(code, 0, out)
        self.assertEqual(json.loads(read(self.pointer))["brainConfig"], self.config.as_posix())
        backups = list((self.home / ".claude" / "pm-brain-backups").rglob("pm-brain.json"))
        self.assertEqual(len(backups), 1)
        self.assertIn("/elsewhere", read(backups[0]))

    def test_uninstall_removes_it(self):
        self.install("--config", "layers/brain.config.json")
        code, out, err = run("uninstall.py", "--brain", self.brain, "--home", self.home)
        self.assertEqual(code, 0, out + err)
        self.assertFalse(self.pointer.exists())


def load_install():
    import importlib.util
    spec = importlib.util.spec_from_file_location("install_under_test", ENGINE / "core/scripts/install.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class QuestionsTest(unittest.TestCase):
    def test_installer_questions_are_flagged_and_point_at_real_sections(self):
        data = json.loads(read(ENGINE / "core/installer/questions.json"))
        core = {q["id"] for q in data["questions"]}
        extra = data["installer_questions"]
        groups = {g["id"] for g in data["installer_groups"]}
        ids = [q["id"] for q in extra]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertFalse(core & set(ids))
        for q in extra:
            self.assertIs(q.get("installer_only"), True, q["id"])
            self.assertIn(q["group"], groups, q["id"])
            for t in q["targets"]:
                if "file" not in t:
                    continue
                path = ENGINE / t["file"] if t["file"].endswith("/") else template(t["file"])
                self.assertTrue(path.exists(), q["id"])
                if "section" in t:
                    self.assertRegex(read(path), r"(?m)^#{1,3} " + re.escape(t["section"]) + "$", q["id"])
        for q in data["questions"]:
            self.assertNotIn("installer_only", q)


if __name__ == "__main__":
    unittest.main()
