"""Tests for core/scripts/upgrade.py. Run: python3 -m unittest discover -s core/scripts/tests

Installs a fake engine 0.1.0 into a temp brain, changes both, then upgrades to 0.2.0.
"""
import json
import pathlib
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _fixture import make_brain, make_engine, read, run, write  # noqa: E402


class UpgradeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="pm-brain-upgrade-"))
        self.engine = make_engine(self.tmp / "engine")
        self.brain = self.tmp / "brain"
        make_brain(self.engine, self.brain)
        e, b = self.engine, self.brain
        # the owner works in the brain
        write(b / "CLAUDE.md", "# CLAUDE.md\n\nRule one, my way.\n")
        write(b / "company/COMPANY.md", "# Company config\n\nmine\n")
        write(b / "core/skills/stress/lessons.md", "# Lessons\n\n- my lesson\n")
        # the engine moves on
        write(e / "core/VERSION", "0.2.0\n")
        write(e / "docs/CHANGELOG.md", "# Changelog\n\n## 0.2.0 (2026-02-01)\n\n- Better rule A\n\n## 0.1.0 (2026-01-01)\n\n- First\n")
        write(e / "core/rules/a.md", "# A\n\nnew rule\n")
        write(e / "core/rules/b.md", "# B\n")
        (e / "core/rules/c.md").unlink()
        write(e / "CLAUDE.md", "# CLAUDE.md\n\nRule one, engine fix.\n")
        write(e / "company/COMPANY.md", "# Company config\n\nnew template\n")
        write(e / "core/skills/stress/lessons.md", "# Lessons\n\nengine header\n")
        write(e / "core/skills/roadmap/SKILL.md", "# Roadmap\n")
        write(e / "core/skills/roadmap/lessons.md", "# Lessons\n")
        # the stress skill learned a step and logged a run; the engine also changed the skill
        write(b / "core/skills/stress/SKILL.md", "---\nname: stress\n---\n# Stress\n\n- learned step\n")
        write(b / "core/skills/stress/runs.md", "# Runs\n\n- 2026-01-05 my run\n")
        write(e / "core/skills/stress/SKILL.md", "---\nname: stress\n---\n# Stress v2\n")
        write(e / "core/skills/stress/runs.md", "# Runs\n\nengine header\n")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def upgrade(self, *extra):
        return run("upgrade.py", self.brain, self.engine, *extra)

    def test_dry_run_shows_plan_and_diff_and_writes_nothing(self):
        before = {p: p.read_bytes() for p in self.brain.rglob("*") if p.is_file()}
        code, out, err = self.upgrade("--dry-run")
        self.assertEqual(code, 0, err)
        self.assertIn("0.1.0 -> 0.2.0", out)
        self.assertIn("Better rule A", out)
        self.assertRegex(out, r"update\s+core/rules/a.md")
        self.assertIn("-old rule", out)
        self.assertIn("+new rule", out)
        self.assertRegex(out, r"CONFLICT\s+CLAUDE.md")
        self.assertRegex(out, r"remove\s+core/rules/c.md")
        self.assertRegex(out, r"add\s+core/rules/b.md")
        after = {p: p.read_bytes() for p in self.brain.rglob("*") if p.is_file()}
        self.assertEqual(before, after)

    def test_mods_and_examples_upgrade_and_the_plugin_files_stay_out(self):
        write(self.engine / "core/mods/rules-loader/plugin.json", '{"version": "2"}\n')
        write(self.engine / "examples/acme-notes/knowledge/x.md", "better fake knowledge\n")
        for rel in ("hooks/hooks.json", "commands/deploy.md", ".claude-plugin/plugin.json"):
            write(self.engine / rel, "{}\n")  # the plugin's own files, when the engine is the plugin
        code, out, err = self.upgrade("--dry-run")
        self.assertEqual(code, 0, err)
        self.assertRegex(out, r"update\s+core/mods/rules-loader/plugin.json")
        self.assertRegex(out, r"update\s+examples/acme-notes/knowledge/x.md")
        self.assertNotRegex(out, r"hooks/hooks.json|commands/deploy.md|\.claude-plugin/")

    def test_without_yes_and_no_terminal_writes_nothing(self):
        code, out, _ = run("upgrade.py", self.brain, self.engine, stdin="")
        self.assertEqual(code, 1)
        self.assertIn("not applied", out)
        self.assertIn("old rule", read(self.brain / "core/rules/a.md"))

    def test_apply_updates_engine_files_only(self):
        code, out, err = self.upgrade("--yes")
        self.assertEqual(code, 0, err + out)
        b = self.brain
        self.assertIn("new rule", read(b / "core/rules/a.md"))
        self.assertTrue((b / "core/rules/b.md").is_file())
        self.assertFalse((b / "core/rules/c.md").exists())
        # conflict: mine kept, engine copy set aside
        self.assertIn("my way", read(b / "CLAUDE.md"))
        incoming = list((b / ".pm-brain/incoming").rglob("CLAUDE.md"))
        self.assertEqual(len(incoming), 1)
        self.assertIn("engine fix", read(incoming[0]))
        # owner-owned: never touched
        self.assertEqual(read(b / "company/COMPANY.md"), "# Company config\n\nmine\n")
        self.assertIn("my lesson", read(b / "core/skills/stress/lessons.md"))
        # new skill arrives whole, lessons included
        self.assertTrue((b / "core/skills/roadmap/lessons.md").is_file())
        # backups of what changed or went
        backups = b / ".pm-brain/backups"
        self.assertIn("old rule", read(next(backups.rglob("a.md"))))
        self.assertIn("to be dropped", read(next(backups.rglob("c.md"))))
        state = json.loads(read(b / ".pm-brain/install.json"))
        self.assertEqual(state["engine_version"], "0.2.0")
        self.assertNotIn("core/rules/c.md", state["files"])

    def test_second_run_after_apply_only_flags_the_conflict(self):
        self.upgrade("--yes")
        code, out, _ = self.upgrade("--dry-run")
        self.assertRegex(out, r"CONFLICT\s+CLAUDE.md")
        self.assertNotRegex(out, r"update\s+core/rules/a.md")

    def test_theirs_takes_the_engine_copy(self):
        code, out, err = self.upgrade("--yes", "--theirs", "CLAUDE.md")
        self.assertEqual(code, 0, err)
        self.assertIn("engine fix", read(self.brain / "CLAUDE.md"))
        self.assertIn("my way", read(next((self.brain / ".pm-brain/backups").rglob("CLAUDE.md"))))

    def test_learned_skill_steps_are_a_conflict_theirs_all_never_takes(self):
        code, out, _ = self.upgrade("--dry-run")
        self.assertRegex(out, r"CONFLICT\s+core/skills/stress/SKILL.md\s+\(.*learned")
        self.assertRegex(out, r"review\s+core/skills/stress/runs.md")
        code, out, err = self.upgrade("--yes", "--theirs", "all")
        self.assertEqual(code, 0, err)
        self.assertIn("engine fix", read(self.brain / "CLAUDE.md"))
        self.assertIn("learned step", read(self.brain / "core/skills/stress/SKILL.md"))
        self.assertIn("my run", read(self.brain / "core/skills/stress/runs.md"))
        incoming = list((self.brain / ".pm-brain/incoming").rglob("SKILL.md"))
        self.assertEqual([read(i) for i in incoming], ["---\nname: stress\n---\n# Stress v2\n"])

    def test_naming_a_learned_skill_takes_it_with_a_backup(self):
        code, out, err = self.upgrade("--yes", "--theirs", "core/skills/stress/SKILL.md")
        self.assertEqual(code, 0, err)
        self.assertIn("Stress v2", read(self.brain / "core/skills/stress/SKILL.md"))
        backups = list((self.brain / ".pm-brain/backups").rglob("SKILL.md"))
        self.assertTrue(any("learned step" in read(b) for b in backups))

    def test_merged_stops_the_flag(self):
        self.upgrade("--yes")
        self.upgrade("--yes", "--merged", "CLAUDE.md", "--merged", "core/skills/stress/SKILL.md")
        code, out, _ = self.upgrade("--dry-run")
        self.assertNotIn("CONFLICT", out)
        self.assertIn("my way", read(self.brain / "CLAUDE.md"))

    def test_owner_owned_template_change_is_listed_for_review(self):
        code, out, _ = self.upgrade("--dry-run")
        self.assertRegex(out, r"review\s+company/COMPANY.md")

    def test_crlf_checkout_is_not_an_edit(self):
        p = self.brain / "core/rules/a.md"
        p.write_bytes(p.read_bytes().replace(b"\n", b"\r\n"))
        code, out, _ = self.upgrade("--dry-run")
        self.assertRegex(out, r"update\s+core/rules/a.md")

    def test_brain_without_record_shows_conflicts(self):
        (self.brain / ".pm-brain/install.json").unlink()
        code, out, _ = self.upgrade("--dry-run")
        self.assertIn("No .pm-brain/install.json", out)
        self.assertRegex(out, r"CONFLICT\s+core/rules/a.md")

    def test_not_a_brain(self):
        code, _, _ = run("upgrade.py", self.tmp, self.engine, "--dry-run")
        self.assertEqual(code, 2)


class SchemaOwnershipTest(unittest.TestCase):
    """Schemas such as decisions/_SCHEMA.md sit in owner-owned folders but are engine-owned
    (core/installer/manifest.json engine_owned), so upgrades reach them and never the owner's records."""

    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="pm-brain-schema-"))
        self.engine = make_engine(self.tmp / "engine")
        write(self.engine / "decisions/_SCHEMA.md", "# Decision schema\n\nv1\n")
        write(self.engine / "knowledge/product/features/_SCHEMA.md", "# Feature schema\n\nv1\n")
        self.brain = self.tmp / "brain"
        make_brain(self.engine, self.brain)
        write(self.brain / "decisions/INDEX.md", "# Decisions\n\n- mine\n")
        write(self.brain / "decisions/2026-01-02-my-call.md", "# My call\n")
        write(self.engine / "core/VERSION", "0.2.0\n")
        write(self.engine / "decisions/_SCHEMA.md", "# Decision schema\n\nv2\n")
        write(self.engine / "decisions/INDEX.md", "# Decisions\n\nnew template\n")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def state(self):
        return json.loads(read(self.brain / ".pm-brain/install.json"))

    def test_manifest_makes_schemas_engine_owned(self):
        here = pathlib.Path(__file__).resolve()
        manifest = json.loads(read(here.parents[3] / "core/installer/manifest.json"))
        sys.path.insert(0, str(here.parents[1]))
        import install as lib
        for rel in ("decisions/_SCHEMA.md", "knowledge/product/features/_SCHEMA.md"):
            self.assertFalse(lib.is_owner_owned(rel, manifest), rel)
        for rel in ("decisions/INDEX.md", "decisions/2026-01-02-x.md", "knowledge/product/features/a.md",
                    "README.md"):  # a brain's root README is its owner's, never engine text (engleaks)
            self.assertTrue(lib.is_owner_owned(rel, manifest), rel)
        self.assertFalse(lib.is_owner_owned("core/mods/README.md", manifest))

    def test_install_records_schemas_as_engine_files(self):
        st = self.state()
        self.assertIn("decisions/_SCHEMA.md", st["files"])
        self.assertNotIn("decisions/_SCHEMA.md", st["seeds"])
        self.assertIn("decisions/INDEX.md", st["seeds"])

    def test_upgrade_updates_the_schema_and_leaves_the_folder_alone(self):
        code, out, err = run("upgrade.py", self.brain, self.engine, "--yes")
        self.assertEqual(code, 0, err + out)
        self.assertIn("v2", read(self.brain / "decisions/_SCHEMA.md"))
        self.assertEqual(read(self.brain / "decisions/INDEX.md"), "# Decisions\n\n- mine\n")
        self.assertTrue((self.brain / "decisions/2026-01-02-my-call.md").is_file())
        self.assertIn("v1", read(next((self.brain / ".pm-brain/backups").rglob("_SCHEMA.md"))))

    def test_edited_schema_is_a_conflict_not_overwritten(self):
        write(self.brain / "decisions/_SCHEMA.md", "# Decision schema\n\nmy field\n")
        code, out, _ = run("upgrade.py", self.brain, self.engine, "--dry-run")
        self.assertRegex(out, r"CONFLICT\s+decisions/_SCHEMA.md")
        run("upgrade.py", self.brain, self.engine, "--yes")
        self.assertIn("my field", read(self.brain / "decisions/_SCHEMA.md"))

    def test_brain_installed_when_schemas_were_owner_owned_migrates(self):
        sf = self.brain / ".pm-brain/install.json"
        st = self.state()
        for rel in ("decisions/_SCHEMA.md", "knowledge/product/features/_SCHEMA.md"):
            st["seeds"][rel] = st["files"].pop(rel)   # the record an older manifest wrote
        sf.write_text(json.dumps(st), encoding="utf-8")
        code, out, err = run("upgrade.py", self.brain, self.engine, "--dry-run")
        self.assertRegex(out, r"update\s+decisions/_SCHEMA.md")
        self.assertNotIn("CONFLICT", out)
        code, out, err = run("upgrade.py", self.brain, self.engine, "--yes")
        self.assertEqual(code, 0, err + out)
        self.assertIn("v2", read(self.brain / "decisions/_SCHEMA.md"))
        st = self.state()
        self.assertIn("decisions/_SCHEMA.md", st["files"])
        self.assertIn("knowledge/product/features/_SCHEMA.md", st["files"])
        self.assertNotIn("decisions/_SCHEMA.md", st["seeds"])


if __name__ == "__main__":
    unittest.main()
