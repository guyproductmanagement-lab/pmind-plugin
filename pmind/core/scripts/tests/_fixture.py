"""Shared fixtures for the script tests.

Config templates: the tests never read the brain's own company/, personal/ or knowledge/ files,
which setup fills. In the engine they read the engine's blank templates; in an installed brain
they read the pristine copies under core/scripts/tests/fixtures/templates/, which ship with the engine.
test_fixtures.py fails in the engine when a copy drifts from its template; refresh them with
  py -3 core/scripts/tests/_fixture.py --refresh      (python3 on Mac and Linux)

make_engine() builds a small fake engine in a temp folder for the install, upgrade and uninstall
tests. Only core/installer/manifest.json, core/installer/questions.json, core/scripts/start.py and the config
templates come from the real engine; the rest are one-line stand-ins, so the tests never depend
on files other work is changing.
"""
import pathlib, shutil, subprocess, sys, unittest

HERE = pathlib.Path(__file__).resolve().parent
ENGINE = HERE.parents[2]
SCRIPTS = ENGINE / "core" / "scripts"
TEMPLATES = HERE / "fixtures" / "templates"

# The engine ships blank config templates: its company name is still the <...> placeholder. A brain
# setup has filled (a real name, or none) and an installed brain (it has an install record) are not.
def _blank_company():
    try:
        text = (ENGINE / "company" / "COMPANY.md").read_text(encoding="utf-8-sig")
    except OSError:
        return False
    return "\n- Name: <" in text.replace("\r\n", "\n")


IN_ENGINE = _blank_company() and not (ENGINE / ".pm-brain" / "install.json").is_file()

# core/mods/ ships only in the engine clone: core/scripts/install.py leaves it out of a brain (the mods install
# as plugins). A test that reads the engine's core/mods/ skips there instead of failing.
HAS_MODS = (ENGINE / "core" / "mods").is_dir()
needs_mods = unittest.skipUnless(HAS_MODS, "no core/mods/ here: the mods live in the engine clone")

# Owner-owned config templates: the files the setup questions write to, plus config a skill reads
# by heading (test_config_headings.py), plus company/checks.json (the starter check rows the owner
# grows; test_writing_settings.py and test_ship.py read the shipped rows). Every file a question in core/installer/questions.json targets
# must be here (test_fixtures.py checks).
TEMPLATE_FILES = [
    "company/COMPANY.md",
    "company/checks.json",
    "company/data.md",
    "company/deck.md",
    "company/design/DESIGN-DECISIONS.md",
    "company/design/design-system.md",
    "company/leak-terms.txt",
    "company/product-terms.md",
    "company/prototype.md",
    "knowledge/data/schema-notes.md",
    "knowledge/org/team.md",
    "knowledge/strategy.md",
    "personal/PERSONAL.md",
    "personal/voice-examples.md",
]

ENGINE_FILES = ["core/installer/manifest.json", "core/installer/questions.json", "core/installer/answers.example.json",
                "core/scripts/start.py"]
REAL = ENGINE_FILES + ["company/COMPANY.md", "personal/PERSONAL.md", "company/leak-terms.txt",
                       "knowledge/strategy.md"]

FAKE = {
    "AGENTS.md": "# AGENTS.md\n\nRule one.\n",
    "CLAUDE.md": "# CLAUDE.md\n\n@AGENTS.md\n",
    "GEMINI.md": "# GEMINI.md\n\n@AGENTS.md\n",
    "INDEX.md": "# Index\n",
    "core/VERSION": "0.1.0\n",
    "docs/CHANGELOG.md": "# Changelog\n\n## 0.1.0 (2026-01-01)\n\n- First\n",
    "README.md": "# Engine\n",
    "core/rules/a.md": "# A\n\nold rule\n",
    "core/rules/c.md": "# C\n\nto be dropped\n",
    "core/skills/stress/SKILL.md": "---\nname: stress\n---\n# Stress\n",
    "core/skills/stress/lessons.md": "# Lessons\n",
    "core/skills/stress/runs.md": "# Runs\n",
    "core/skills/stress/checks/reader.md": "# Reader checks\n",
    "core/skills/notes/SKILL.md": "---\nname: notes\n---\n# Notes\n",
    "core/skills/notes/lessons.md": "# Lessons\n",
    "core/skills/_learn.md": "# Learn\n",
    ".claude/commands/load.md": "# /load\n",
    ".claude/commands/save.md": "# /save\n",
    ".claude/commands/deslop.md": "# /deslop\n",
    ".claude/commands/gates.md": "# /gates\n",
    ".claude/commands/selftest.md": "# /selftest\n",
    ".claude/commands/lessons/load.md": "# Lessons: /load\n",
    "decisions/INDEX.md": "# Decision records\n",
    "core/evals/run_evals.py": "print('evals')\n",
    # excluded from every brain
    "examples/acme-notes/knowledge/x.md": "fake knowledge\n",
    "core/mods/rules-loader/plugin.json": "{}\n",
    ".github/workflows/ci.yml": "on: push\n",
    ".claude-plugin/marketplace.json": "{}\n",
    "docs/CONTRIBUTING.md": "# Contributing\n",
    "core/evals/results/run.json": "{}\n",
    "core/scripts/__pycache__/start.cpython-313.pyc": "x",
}

EXCLUDED = ["examples", "core/mods", ".github", ".claude-plugin",
            "docs/CONTRIBUTING.md", "core/evals/results", "core/scripts/__pycache__"]


def template(rel):
    """Path of the blank template for an owner-owned config file."""
    return ENGINE / rel if IN_ENGINE else TEMPLATES / rel


def copy_templates(root, rels=TEMPLATE_FILES):
    root = pathlib.Path(root)
    for rel in rels:
        dest = root / rel
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(template(rel), dest)
    return root


def make_engine(root):
    root = pathlib.Path(root)
    for rel in REAL:
        dest = root / rel
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(template(rel) if rel not in ENGINE_FILES else ENGINE / rel, dest)
    for rel, text in FAKE.items():
        dest = root / rel
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_text(text, encoding="utf-8", newline="\n")
    return root


def run(script, *args, stdin=None):
    r = subprocess.run([sys.executable, "-I", str(SCRIPTS / script), *map(str, args)], input=stdin,
                       capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout, r.stderr


def write(path, text):
    path = pathlib.Path(path)
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def read(path):
    return pathlib.Path(path).read_text("utf-8")


def refresh():
    if not IN_ENGINE:
        print("_fixture.py --refresh runs in the engine only; a brain's own config is not a template")
        return 2
    for rel in TEMPLATE_FILES:
        dest = TEMPLATES / rel
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_bytes((ENGINE / rel).read_bytes().replace(b"\r\n", b"\n"))
        print(f"  copied {rel}")
    return 0


if __name__ == "__main__":
    if sys.argv[1:] == ["--refresh"]:
        sys.exit(refresh())
    print(__doc__)
