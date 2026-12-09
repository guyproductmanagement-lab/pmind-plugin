#!/usr/bin/env python3
"""Install a PM Brain from a clone of the engine, or put its commands into ~/.claude.

  python3 core/scripts/install.py <target>              copy the engine into <target>, then run start.py there
  python3 core/scripts/install.py <target> --dry-run    list what would be copied, write nothing
  python3 core/scripts/install.py <target> --no-start   copy only; run core/scripts/start.py later
  python3 core/scripts/install.py <target> --answers a.json   pass an answers file to start.py

  Optional, only to use the brain's commands and skills from other folders (in the brain folder they
  already work: .claude/commands/ and the .claude/skills/ stubs ship in the repo):
  python3 core/scripts/install.py --claude-home         from a brain: copy /load, /save, /deslop and /gates into
                                                   ~/.claude, write a short ~/.claude/skills/<name>/SKILL.md
                                                   stub per brain skill (name, description, one line that
                                                   points at <brain>/core/skills/<name>/SKILL.md, lessons in
                                                   <brain>/core/skills/<name>/lessons.md), write
                                                   ~/.claude/pm-brain-root, and record each in
                                                   ~/.claude/pm-brain-installs.json. A full skill folder an
                                                   earlier install copied becomes a stub (backed up if edited).
                                                   Asks first: with no yes on record it lists what it would
                                                   write, writes nothing and exits 3
  python3 core/scripts/install.py --claude-home --yes   the owner said yes: record it, then copy
  python3 core/scripts/install.py --claude-home --no    the owner said no: record it, write nothing, never ask again
  python3 core/scripts/install.py --claude-home --ask   ask again although a no is on record
  python3 core/scripts/install.py --claude-home --dry-run

  python3 core/scripts/install.py --engine <path> --brain <path>
                                                   write a short ~/.claude/skills/<name>/SKILL.md stub per
                                                   engine skill: its name, its description plus the brain's
                                                   § Skill triggers rows, and one line that points at the
                                                   engine copy. The brain's own skills get one too: each
                                                   <layer>/skills/<name>/SKILL.md under the company and person
                                                   layers (brain.config.json "layers", else company/ and
                                                   person/), pointing at the brain copy; a brain skill with an
                                                   engine skill's name wins, person over company. Each stub
                                                   is recorded; a stub is rewritten when the skill's version
                                                   or description changes, and a file the installer did not
                                                   write is never overwritten.

  python3 core/scripts/install.py --brain <path> [--config FILE]
                                                   write ~/.claude/pm-brain.json, the pointer every mod
                                                   reads when a session starts outside the brain:
                                                   {"brainConfig": "<FILE>"}; FILE defaults to
                                                   <brain>/brain.config.json and must exist. Recorded in
                                                   ~/.claude/pm-brain-installs.json, so uninstall.py removes
                                                   it. A pointer at another brain is left alone and named;
                                                   --force backs it up and replaces it (uninstall restores it).

The copy skips what a brain does not need (core/installer/manifest.json "exclude"): examples/,
.github/, .claude-plugin/, core/mods/ (installed as plugins), core/evals/results/, __pycache__, .git
and docs/CONTRIBUTING.md. The target must be empty or hold no file the
copy would overwrite. It writes <target>/.pm-brain/install.json: the engine version and a hash of
every file copied, so core/scripts/upgrade.py can tell your edits from engine changes.

--claude-home writes nothing in ~/.claude until the owner says yes once. The answer is kept in
<brain>/.pm-brain/claude-home-consent (git ignores .pm-brain/, so each machine answers for its own
~/.claude). No answer on record: exit 3, the list of what it would write, nothing written. A yes:
later runs copy what changed without asking. A no: exit 0, nothing written, until --ask or --yes.
uninstall.py clears a yes, so the next run asks again. Startup and /load never run it. --dry-run never asks and never records.

--claude-home never overwrites a file in ~/.claude it did not put there; it names it and moves
on (--force backs it up, then replaces it; uninstall.py restores the backup). A file already
there and identical is recorded as adopted, and uninstall.py leaves it in place.

<target> --force replaces clashing files, after copying each to <target>/.pm-brain/backups/<time>/.
On an existing brain that puts blank templates over your own files: upgrade with core/scripts/upgrade.py.
Undo both with core/scripts/uninstall.py. Plain Python 3, standard library only. On Windows use py -3.
"""
import argparse, datetime, fnmatch, hashlib, json, os, pathlib, re, shutil, subprocess, sys

STATE_DIR = ".pm-brain"
STATE_FILE = "install.json"
HOME_RECORD = "pm-brain-installs.json"
ROOT_POINTER = "pm-brain-root"
CONFIG_POINTER = "pm-brain.json"
BACKUPS = "pm-brain-backups"
COMMANDS = ["load", "save", "deslop", "gates"]
CONSENT_FILE = "claude-home-consent"
NEEDS_CONSENT = 3  # exit code: --claude-home has no yes on record and wrote nothing


# ---------- shared helpers (upgrade.py and uninstall.py import these) ----------

def repo_root():
    return pathlib.Path(__file__).resolve().parents[2]


def now_stamp():
    return f"{datetime.datetime.now():%Y%m%d-%H%M%S}"


def today():
    return datetime.date.today().isoformat()


def load_manifest(engine):
    path = engine / "core" / "installer" / "manifest.json"
    if not path.is_file():
        raise SystemExit(f"{engine} has no core/installer/manifest.json; point --engine at a PM Brain engine clone")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def read_version(root):
    """core/VERSION; a brain or engine from before the root cleanup keeps it at the root."""
    for f in (root / "core" / "VERSION", root / "VERSION"):
        if f.is_file():
            return f.read_text("utf-8").strip()
    return None


def matches(rel, pattern):
    """rel is a POSIX path relative to the root. See core/installer/manifest.json "about"."""
    parts = rel.split("/")
    folder = pattern.endswith("/")
    anchored = folder or pattern.startswith("/") or "/" in pattern.strip("/")
    pat = pattern.strip("/").split("/")
    if not anchored:
        return any(fnmatch.fnmatchcase(p, pat[0]) for p in parts)
    if len(parts) < len(pat):
        return False
    if not all(fnmatch.fnmatchcase(parts[i], pat[i]) for i in range(len(pat))):
        return False
    return len(parts) == len(pat) or folder


def matches_any(rel, patterns):
    return any(matches(rel, p) for p in patterns)


def is_owner_owned(rel, manifest):
    """Owner-owned unless an engine_owned pattern claims it back, such as a schema file
    that sits in an owner-owned folder but is engine text upgrades must reach."""
    return (matches_any(rel, manifest.get("owner_owned", []))
            and not matches_any(rel, manifest.get("engine_owned", [])))


def is_engine_clone(root):
    """True for the engine (it holds core/mods/ or the plugin marketplace, which the copy leaves out),
    False for a brain install() made."""
    root = pathlib.Path(root)
    return (root / "core" / "mods").is_dir() or (root / ".claude-plugin" / "marketplace.json").is_file()


def engine_only_test(root):
    """In a brain install() made: a function rel -> True for a path the copy leaves out on purpose
    (manifest "exclude", and not one the brain makes itself, such as brain.config.json or local/).
    A link or cite to such a path points at the engine clone: examples/, core/mods/, docs/CONTRIBUTING.md.
    In the engine, or with no manifest, every path is checked: the function says False."""
    root = pathlib.Path(root)
    try:
        manifest = json.loads((root / "core" / "installer" / "manifest.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        manifest = None
    if manifest is None or is_engine_clone(root):
        return lambda rel: False
    exclude = manifest.get("exclude", [])
    return lambda rel: matches_any(rel, exclude) and not is_owner_owned(rel, manifest)


def digest_bytes(data):
    """sha256 of the file; text files hash with LF line ends, so a CRLF checkout is not an edit."""
    if b"\0" not in data:
        data = data.replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def digest(path):
    return digest_bytes(path.read_bytes())


def digest_dir(path):
    h = hashlib.sha256()
    for f in sorted(p for p in path.rglob("*") if p.is_file() and "__pycache__" not in p.parts):
        h.update(f.relative_to(path).as_posix().encode("utf-8") + b"\0" + digest(f).encode() + b"\n")
    return h.hexdigest()


def engine_files(engine, manifest):
    """Every engine file a brain gets, as sorted POSIX paths."""
    exclude = manifest.get("exclude", [])
    listed = None
    if (engine / ".git").exists() and shutil.which("git"):
        r = subprocess.run(["git", "-C", str(engine), "ls-files", "-co", "--exclude-standard", "-z"],
                           capture_output=True)
        if r.returncode == 0:
            listed = [x for x in r.stdout.decode("utf-8", "replace").split("\0") if x]
    if listed is None:
        listed = []
        for top, dirs, files in os.walk(engine):
            rel_top = pathlib.Path(top).relative_to(engine).as_posix()
            rel_top = "" if rel_top == "." else rel_top + "/"
            dirs[:] = [d for d in dirs if not matches_any(rel_top + d, exclude)]
            listed += [rel_top + f for f in files]
    out = []
    for rel in listed:
        if matches_any(rel, exclude) or not (engine / rel).is_file():
            continue
        out.append(rel)
    return sorted(set(out))


def write_json(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def load_state(brain):
    f = brain / STATE_DIR / STATE_FILE
    return json.loads(f.read_text("utf-8")) if f.is_file() else None


def write_state(brain, state):
    d = brain / STATE_DIR
    write_json(d / STATE_FILE, state)
    gi = d / ".gitignore"
    if not gi.is_file():
        with open(gi, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("backups/\nincoming/\n")


def claude_dir(home):
    return pathlib.Path(home) / ".claude"


def brain_key(brain):
    return pathlib.Path(brain).resolve().as_posix()


def load_record(claude):
    f = claude / HOME_RECORD
    if f.is_file():
        return json.loads(f.read_text("utf-8"))
    return {"about": "What PM Brain scripts put in this folder, per brain. core/scripts/uninstall.py removes exactly these.",
            "brains": {}}


def is_brain(path):
    """A brain has its manual (AGENTS.md, or CLAUDE.md in a brain from before AGENTS.md) and company/COMPANY.md."""
    return (((path / "AGENTS.md").is_file() or (path / "CLAUDE.md").is_file())
            and (path / "company" / "COMPANY.md").is_file())


def inside(path, parent):
    try:
        pathlib.Path(path).resolve().relative_to(pathlib.Path(parent).resolve())
        return True
    except ValueError:
        return False


# ---------- install into a target ----------

def install(engine, target, dry_run, force):
    manifest = load_manifest(engine)
    files = engine_files(engine, manifest)
    if not files:
        print(f"install: no engine files found under {engine}", file=sys.stderr)
        return 2
    if target.exists() and not target.is_dir():
        print(f"install: {target} is a file", file=sys.stderr)
        return 2
    if inside(target, engine) or inside(engine, target):
        print("install: the target must be outside the engine clone, and the engine outside the target", file=sys.stderr)
        return 2
    clashes = [rel for rel in files if (target / rel).exists()]
    if clashes and not force:
        print(f"install: {target} already holds {len(clashes)} file(s) the copy would overwrite:", file=sys.stderr)
        for rel in clashes[:10]:
            print(f"  {rel}", file=sys.stderr)
        print("Pick an empty folder, or one that holds only documents to migrate. An existing brain upgrades "
              "with core/scripts/upgrade.py.", file=sys.stderr)
        return 2
    tops = {}
    for rel in files:
        top = rel.split("/")[0]
        tops[top] = tops.get(top, 0) + 1
    version = read_version(engine)
    print(f"install: engine {version or '(no VERSION)'} from {engine}")
    print(f"install: {len(files)} files into {target}")
    for top in sorted(tops):
        print(f"  {top:<24} {tops[top]}")
    links = [rel for rel in files if (target / rel).is_symlink()]
    if links:
        print(f"install: {target} holds {len(links)} symlink(s) where the copy would write; a copy would "
              "write through them to files outside the brain:", file=sys.stderr)
        for rel in links[:10]:
            print(f"  {rel}", file=sys.stderr)
        return 2
    backup = target / STATE_DIR / "backups" / now_stamp()
    if clashes:
        print(f"install: --force replaces {len(clashes)} file(s); each is first copied to {backup}")
        if is_brain(target):
            print("install: the target is already a brain. --force puts the blank templates over its own "
                  "files (backed up as above); core/scripts/upgrade.py upgrades a brain and never touches them.")
    if dry_run:
        print("Dry run: nothing written.")
        return 0
    history = [{"date": today(), "action": "install", "version": version}]
    old_state = target / STATE_DIR / STATE_FILE
    if clashes and old_state.is_file():
        clashes = clashes + [f"{STATE_DIR}/{STATE_FILE}"]
        try:
            history = json.loads(old_state.read_text("utf-8")).get("history", []) + \
                [{"date": today(), "action": "install --force", "version": version}]
        except ValueError:
            pass
    for rel in clashes:
        src = target / rel
        if src.is_file():
            (backup / rel).parent.mkdir(exist_ok=True, parents=True)
            shutil.copy2(src, backup / rel)
    if clashes:
        print(f"install: backed up {len(clashes)} file(s) to {backup}")
    state = {"engine_version": version, "installed": today(), "engine": engine.resolve().as_posix(),
             "files": {}, "seeds": {}, "history": history}
    for rel in files:
        dest = target / rel
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copy2(engine / rel, dest)
        key = "seeds" if is_owner_owned(rel, manifest) else "files"
        state[key][rel] = digest(dest)
    write_state(target, state)
    print(f"install: wrote {target / STATE_DIR / STATE_FILE}")
    return 0


def run_start(target, answers, dry_run):
    cmd = [sys.executable, str(target / "core" / "scripts" / "start.py"), "--root", str(target)]
    if answers:
        cmd += ["--answers", str(pathlib.Path(answers).resolve())]
    if dry_run:
        cmd.append("--dry-run")
    print("\ninstall: now running the setup interview, core/scripts/start.py, once"
          + (" with your answers file" if answers else "") + ".", flush=True)
    print("  This is the same interview the README calls the start script; you do not need to run it again.")
    print("  Press Enter to skip any question. To set up later instead, install with --no-start.")
    print("  " + " ".join(["start.py"] + cmd[2:]) + "\n", flush=True)
    return subprocess.run(cmd, cwd=str(target)).returncode


def python_cmd():
    return "py -3" if os.name == "nt" else "python3"


NEXT = """\
Next steps
  1. cd {target}
  2. git init, then git add -A and git commit -m "Set up PM brain"
  3. Open Claude Code there; it loads by itself (the SessionStart hook in .claude/settings.json)
  4. Run /selftest (bash core/scripts/selftest.sh); every row should pass, warn or skip
  5. Optional: mods, a private copy on GitHub, the commands from any folder: docs/install.md
Undo: docs/install.md, section Uninstall."""


# ---------- install into ~/.claude ----------

def claude_sources(brain):
    """(rel under ~/.claude, kind, source path) for everything --claude-home puts there."""
    out = []
    for name in COMMANDS:
        src = brain / ".claude" / "commands" / f"{name}.md"
        if src.is_file():
            out.append((f"commands/{name}.md", "file", src))
    skills = brain / "core" / "skills"
    if skills.is_dir():
        for d in sorted(skills.iterdir()):
            if d.is_dir() and not d.name.startswith(("_", ".")) and (d / "SKILL.md").is_file():
                out.append((f"skills/{d.name}/SKILL.md", "stub", d))
    return out


def brain_stub_text(skill_dir):
    """The ~/.claude stub for a brain skill: its name and description, and a pointer at the brain
    copy, so the skill's relative links resolve and its lessons stay in the brain."""
    brain = skill_dir.parent.parent
    fm = front_matter((skill_dir / "SKILL.md").read_text("utf-8"))
    name = fm.get("name") or skill_dir.name
    lessons = (skill_dir / "lessons.md").resolve().as_posix()
    return stub_text(skill_dir, skill_dir.name, fm.get("description", ""),
                     skill_triggers(brain).get(name, []),
                     extra=f"Log lessons in `{lessons}`, never next to this stub.\n")


def hash_of(path, kind):
    if kind == "dir":
        return digest_dir(path) if path.is_dir() else None
    if kind == "stub" and path.is_dir():  # the skill folder in the brain: hash the stub it makes
        return digest_bytes(brain_stub_text(path).encode("utf-8"))
    return digest(path) if path.is_file() else None


def copy_item(src, dest, kind):
    if kind == "stub":
        dest.parent.mkdir(exist_ok=True, parents=True)
        with open(dest, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(brain_stub_text(src))
    elif kind == "dir":
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(src, dest, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    else:
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copy2(src, dest)


def backup_item(path, claude, stamp, rel):
    dest = claude / BACKUPS / stamp / rel
    dest.parent.mkdir(exist_ok=True, parents=True)
    if path.is_dir():
        shutil.copytree(path, dest)
    else:
        shutil.copy2(path, dest)
    return dest.relative_to(claude).as_posix()


def consent_path(brain):
    return pathlib.Path(brain) / STATE_DIR / CONSENT_FILE


def read_consent(brain):
    """The owner's answer to the ~/.claude writes: {"answer": "yes"|"no", "date": ...} or None."""
    f = consent_path(brain)
    try:
        data = json.loads(f.read_text("utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and data.get("answer") in ("yes", "no") else None


def write_consent(brain, answer, claude):
    write_json(consent_path(brain), {
        "about": "The owner's answer to install.py --claude-home writing into ~/.claude on this machine. "
                 "Delete this file, or run install.py --claude-home --ask, to be asked again.",
        "answer": answer, "date": today(), "claudeDir": str(claude)})


def claude_home(brain, home, dry_run, force, consent=None):
    """consent: "yes" (--yes), "no" (--no), "ask" (--ask) or None (use the answer on record)."""
    if not is_brain(brain):
        print(f"install: {brain} is not a brain (no AGENTS.md or CLAUDE.md, and company/COMPANY.md)", file=sys.stderr)
        return 2
    claude = claude_dir(home)
    cfg = os.environ.get("CLAUDE_CONFIG_DIR")
    if cfg and pathlib.Path(cfg).expanduser().resolve() != claude.resolve():
        # Claude Code reads commands and skills from CLAUDE_CONFIG_DIR when it is set
        print(f"install: CLAUDE_CONFIG_DIR is {cfg}: Claude Code reads commands and skills from there, "
              f"not {claude}. After this, copy {claude / 'commands'} and {claude / 'skills'} into it, "
              "or unset CLAUDE_CONFIG_DIR.")
    record = load_record(claude)
    key = brain_key(brain)
    entry = record["brains"].setdefault(key, {"items": {}})
    items = entry["items"]
    others = {rel: k for k, e in record["brains"].items() if k != key for rel in e.get("items", {})}
    stamp = now_stamp()
    pointer = claude / ROOT_POINTER
    legacy = pointer.is_file() and pointer.read_text("utf-8").strip() in (str(brain), key)
    root_tmp = None
    actions = []

    plan = claude_sources(brain)
    for rel, kind, src in plan:
        dest = claude / rel
        new = hash_of(src, kind)
        cur = hash_of(dest, kind)
        mine = rel in items
        old_rel = rel.rsplit("/", 1)[0] if kind == "stub" else None
        old_copy = items.get(old_rel) if old_rel else None
        if old_copy and old_copy.get("kind") == "dir" and not dest.parent.is_symlink():
            # An earlier install copied the whole skill folder: its relative links broke and lessons
            # logged there were lost on reinstall. Replace it with a stub; keep an edited copy.
            edited = hash_of(claude / old_rel, "dir") not in (None, old_copy.get("sha256"))
            actions.append(("migrate", rel, kind, src, "folder" if edited else "drop",
                            "full copy becomes a stub" + ("; the edited copy is backed up, merge its lessons "
                                                          f"into {(src / 'lessons.md').as_posix()}" if edited else "")))
        elif dest.is_symlink():
            actions.append(("skip", rel, kind, src, None, "a symlink; left alone, remove or replace it by hand"))
        elif cur is None:
            actions.append(("add", rel, kind, src, None, None))
        elif cur == new:
            if not mine:
                actions.append(("adopt", rel, kind, src, None, None))
            elif items[rel].get("sha256") != new:
                actions.append(("record", rel, kind, src, None, None))
        elif mine:
            edited = items[rel].get("sha256") != cur
            bk = "restore" if items[rel].get("adopted") else ("backup" if edited else None)
            actions.append(("update", rel, kind, src, bk, None))
        elif rel in others and not force:
            actions.append(("skip", rel, kind, src, None, f"installed by another brain, {others[rel]}"))
        elif legacy and not force:
            actions.append(("update", rel, kind, src, "folder" if kind == "stub" else "backup",
                            "earlier /load copy of this brain"))
        elif force:
            actions.append(("replace", rel, kind, src, "restore", None))
        else:
            actions.append(("skip", rel, kind, src, None, "not put there by this brain; --force backs it up and replaces it"))

    # ~/.claude/pm-brain-root: one line, the brain path
    rel = ROOT_POINTER
    want = str(brain) + "\n"
    cur_text = pointer.read_text("utf-8") if pointer.is_file() else None
    if cur_text is None:
        actions.append(("add", rel, "pointer", None, None, None))
    elif cur_text.strip() in (str(brain), key):
        if rel not in items:
            actions.append(("adopt", rel, "pointer", None, None, None))
    elif force:
        actions.append(("replace", rel, "pointer", None, "restore", f"pointed at {cur_text.strip()}"))
    else:
        actions.append(("skip", rel, "pointer", None, None,
                        f"points at {cur_text.strip()}; --force points it here (uninstall points it back)"))

    changed = [a for a in actions if a[0] != "skip"]
    on_record = read_consent(brain)
    answer = on_record.get("answer") if on_record else None
    if consent == "no" and not dry_run:
        write_consent(brain, "no", claude)
        print(f"install: nothing written to {claude}; the no is recorded in {consent_path(brain)}. "
              "install.py --claude-home --ask asks again.")
        return 0
    if not dry_run and consent != "yes" and answer == "no" and consent != "ask":
        print(f"install: nothing written to {claude}; the owner said no on {on_record.get('date', '?')}. "
              "install.py --claude-home --ask asks again.")
        return 0
    needs_yes = not dry_run and consent != "yes" and (answer != "yes" or consent == "ask")
    if needs_yes:
        print(f"install: needs your yes before writing to {claude}. Nothing written. It would:")
    else:
        print(f"install: {claude}" + (" (dry run, nothing written)" if dry_run else ""))
    for act, rel, kind, src, bk, why in actions:
        print(f"  {act:<8} {rel}" + (f"  ({why})" if why else ""))
    if not actions:
        print("  everything current")
    if needs_yes or (dry_run and answer != "yes"):
        if changed:
            print(f"  {'record':<8} {HOME_RECORD}  (what it wrote, so uninstall.py removes exactly that)")
        print("  It never overwrites a file it did not put there; core/scripts/uninstall.py removes all of it.")
    if dry_run:
        if answer != "yes":
            print("install: no yes on record; a real run asks first (exit 3)")
        return 0
    if needs_yes:
        print("install: rerun with --yes to copy these and remember the yes, or --no to skip and not ask again.")
        return NEEDS_CONSENT
    if consent == "yes" and answer != "yes":
        write_consent(brain, "yes", claude)
        print(f"install: yes recorded in {consent_path(brain)}")

    for act, rel, kind, src, bk, why in changed:
        dest = claude / rel
        backup = None
        if bk in ("folder", "drop"):  # a full skill copy from an earlier install: the folder goes
            folder = dest.parent
            if bk == "folder" and folder.is_dir():
                backup = backup_item(folder, claude, stamp, folder.relative_to(claude).as_posix())
                print(f"  backup   {folder.relative_to(claude).as_posix()} -> {backup}")
            if folder.is_dir() and not folder.is_symlink():
                shutil.rmtree(folder)
            items.pop(folder.relative_to(claude).as_posix(), None)
            bk = None
        elif bk and dest.exists():
            backup = backup_item(dest, claude, stamp, rel)
        if kind == "pointer":
            dest.parent.mkdir(exist_ok=True, parents=True)
            with open(dest, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(want)
            h = digest(dest)
        else:
            if act != "adopt" and act != "record":
                copy_item(src, dest, kind)
            h = hash_of(dest, kind)
        old = items.get(rel, {})
        restore = old.get("restore")
        if bk == "restore" and backup:
            restore = backup
        items[rel] = {"kind": "file" if kind in ("pointer", "stub") else kind, "sha256": h,
                      "installed": old.get("installed", today()), "updated": today()}
        if restore:
            items[rel]["restore"] = restore
        if act == "adopt" or (act == "record" and old.get("adopted")):
            items[rel]["adopted"] = True  # was there before; uninstall leaves it in place
        if backup and bk == "backup":
            print(f"  backup   {rel} -> {backup}")
        if rel in others:
            record["brains"][others[rel]]["items"].pop(rel, None)
    write_json(claude / HOME_RECORD, record)
    print(f"install: recorded in {claude / HOME_RECORD}")
    return 0


# ---------- the config pointer, ~/.claude/pm-brain.json ----------

def config_pointer(brain, config, home, dry_run, force):
    """Write ~/.claude/pm-brain.json -> config and record it under this brain."""
    config = pathlib.Path(config).expanduser().resolve()
    if not config.is_file():
        print(f"install: {config} not found; build it first (core/scripts/make_config.py)", file=sys.stderr)
        return 2
    claude = claude_dir(home)
    dest = claude / CONFIG_POINTER
    want = json.dumps({"brainConfig": config.as_posix()}, indent=2, ensure_ascii=False) + "\n"
    record = load_record(claude)
    key = brain_key(brain)
    items = record["brains"].setdefault(key, {"items": {}})["items"]
    others = {k for k, e in record["brains"].items() if k != key and CONFIG_POINTER in e.get("items", {})}
    cur = dest.read_text("utf-8") if dest.is_file() else None
    try:
        cur_target = json.loads(cur).get("brainConfig") if cur else None
    except (ValueError, AttributeError):
        cur_target = None
    if cur == want or (cur_target and pathlib.Path(cur_target) == config):
        # Same brain; other keys (the gate picker's answers, core/scripts/gates.py) are kept.
        act, why = ("record", None) if CONFIG_POINTER not in items else ("current", None)
    elif cur is None:
        act, why = "add", None
    elif force:
        act, why = "replace", f"pointed at {cur_target or 'something unreadable'}"
    else:
        print(f"install: {dest} points at {cur_target or 'something unreadable'}; left alone "
              "(--force backs it up and points it here)")
        return 1
    print(f"install: {act:<8} {dest} -> {config.as_posix()}" + (f"  ({why})" if why else "")
          + (" (dry run, nothing written)" if dry_run else ""))
    if dry_run or act == "current":
        return 0
    old = items.get(CONFIG_POINTER, {})
    restore = old.get("restore")
    if act == "replace":
        restore = backup_item(dest, claude, now_stamp(), CONFIG_POINTER)
        print(f"  backup   {CONFIG_POINTER} -> {restore}")
    if act != "record":
        dest.parent.mkdir(exist_ok=True, parents=True)
        with open(dest, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(want)
    items[CONFIG_POINTER] = {"kind": "file", "sha256": digest(dest), "target": config.as_posix(),
                             "installed": old.get("installed", today()), "updated": today()}
    if restore:
        items[CONFIG_POINTER]["restore"] = restore
    if act == "record":
        items[CONFIG_POINTER]["adopted"] = True  # was there with this text; uninstall leaves it
    for k in others:
        record["brains"][k]["items"].pop(CONFIG_POINTER, None)
    write_json(claude / HOME_RECORD, record)
    print(f"install: recorded in {claude / HOME_RECORD}")
    return 0


# ---------- skill stubs in ~/.claude/skills ----------

TRIGGER_FILES = [  # first one that exists wins, per config
    ["company/COMPANY.md"],
    ["personal/PERSONAL.md", "person/PERSONAL.md"],
]


def front_matter(text):
    """The name, description and version fields of a SKILL.md front matter, as plain strings."""
    lines = text.replace("\r\n", "\n").split("\n")
    if not lines or lines[0].strip() != "---":
        return {}
    out, key, block = {}, None, []
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if key and (line.startswith((" ", "\t")) or not line.strip()):
            block.append(line.strip())
            continue
        if key:
            out[key] = " ".join(x for x in block if x)
            key, block = None, []
        if ":" in line and not line.startswith((" ", "\t")):
            k, v = line.split(":", 1)
            k, v = k.strip(), v.strip()
            if v in (">", ">-", "|", "|-", ">+", "|+"):
                key = k
            else:
                if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
                    v = v[1:-1]
                out[k] = v
    if key:
        out[key] = " ".join(x for x in block if x)
    return out


def section_rows(text, heading):
    """Body rows of the first table under '## <heading>', as lists of cell strings."""
    rows, inside_section = [], False
    for line in text.replace("\r\n", "\n").split("\n"):
        if line.startswith("#"):
            inside_section = line.lstrip("#").strip() == heading
            continue
        if not inside_section or not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if all(set(c) <= set("-: ") for c in cells):
            continue
        rows.append(cells)
    return rows[1:] if rows else []  # drop the header row


def skill_triggers(brain):
    """{skill name: [trigger text, ...]} from § Skill triggers in the brain's config files."""
    out = {}
    for options in TRIGGER_FILES:
        f = next((brain / o for o in options if (brain / o).is_file()), None)
        if f is None:
            continue
        for cells in section_rows(f.read_text("utf-8"), "Skill triggers"):
            if len(cells) < 2 or not cells[0] or not cells[1] or cells[0].startswith("<"):
                continue
            words = re.sub(r"\s*\(from [^)]*\)\s*$", "", cells[1]).strip()
            if words and words not in out.get(cells[0], []):
                out.setdefault(cells[0], []).append(words)
    return out


def engine_skills(root):
    """The skill folders under root/skills/: root is the engine's core/ or a brain layer."""
    skills = root / "skills"
    if not skills.is_dir():
        return []
    return [d for d in sorted(skills.iterdir())
            if d.is_dir() and not d.name.startswith(("_", ".")) and (d / "SKILL.md").is_file()]


LAYER_DIRS = {  # used when the brain has no brain.config.json "layers"; first one that exists wins
    "company": ["company"],
    "person": ["person", "personal"],
}
LAYER_ORDER = ["company", "person"]  # later layers win a name clash


def brain_layers(brain):
    """[(layer, folder)] for the brain's company and person layers, from brain.config.json "layers"
    (paths relative to the brain), else the first folder in LAYER_DIRS that exists."""
    layers = {}
    cfg = brain / "brain.config.json"
    if cfg.is_file():
        try:
            got = json.loads(cfg.read_text(encoding="utf-8-sig")).get("layers") or {}
        except ValueError:
            got = {}
        if isinstance(got, dict):
            layers = {k: v for k, v in got.items() if isinstance(v, str) and v}
    out = []
    for name in LAYER_ORDER:
        options = [layers[name]] if name in layers else LAYER_DIRS[name]
        folder = next((brain / o for o in options if (brain / o).is_dir()), None)
        if folder is not None:
            out.append((name, folder))
    return out


def brain_skills(brain):
    """{folder name: skill dir} for the skills under each layer's skills/, later layers winning."""
    out = {}
    for _, folder in brain_layers(brain):
        for d in engine_skills(folder):
            out[d.name] = d
    return out


def stub_text(skill_dir, name, description, triggers, extra=""):
    desc = description
    if triggers:
        desc = (desc + " " if desc else "") + "Also use for: " + ", ".join(triggers) + "."
    desc = " ".join(desc.split())
    path = (skill_dir / "SKILL.md").resolve().as_posix()
    return (f"---\nname: {name}\ndescription: >-\n  {desc}\n---\n\n"
            f"Read `{path}` on disk and follow it.\n" + extra)


def skill_stubs(engine, brain, home, dry_run):
    """Write ~/.claude/skills/<name>/SKILL.md for each engine skill and each brain layer skill:
    a pointer at the copy on disk."""
    if not (engine / "core" / "skills").is_dir():
        print(f"install: {engine} has no core/skills/ folder; point --engine at a PM Brain engine clone", file=sys.stderr)
        return 2
    if not brain.is_dir():
        print(f"install: {brain} is not a folder", file=sys.stderr)
        return 2
    claude = claude_dir(home)
    record = load_record(claude)
    items = record["brains"].setdefault(brain_key(brain), {"items": {}}).setdefault("items", {})
    engine_version = read_version(engine)
    triggers = skill_triggers(brain)
    sources = {d.name: (d, True) for d in engine_skills(engine / "core")}
    for name, d in brain_skills(brain).items():
        sources[name] = (d, False)
    actions = []  # (act, rel, text, meta, why)
    for folder_name in sorted(sources):
        d, from_engine = sources[folder_name]
        fm = front_matter((d / "SKILL.md").read_text("utf-8"))
        name = fm.get("name") or d.name
        meta = {"version": fm.get("version") or (engine_version if from_engine else ""),
                "description": fm.get("description", ""),
                "source": (d / "SKILL.md").resolve().as_posix()}
        text = stub_text(d, d.name, meta["description"], triggers.get(name, []))
        rel = f"skills/{d.name}/SKILL.md"
        dest = claude / rel
        cur = digest(dest) if dest.is_file() and not dest.is_symlink() else None
        mine = items.get(rel, {}).get("stub")
        if dest.is_symlink() or (dest.exists() and not dest.is_file()):
            actions.append(("skip", rel, text, meta, "not a plain file; left alone"))
        elif cur is None:
            actions.append(("add", rel, text, meta, None))
        elif mine and cur != items[rel].get("sha256"):
            actions.append(("skip", rel, text, meta, "edited since the installer wrote it; left alone"))
        elif mine:
            old = items[rel]
            if cur != digest_bytes(text.encode("utf-8")) or old.get("version") != meta["version"] \
                    or old.get("description") != meta["description"]:
                actions.append(("update", rel, text, meta, None))
        elif cur == digest_bytes(text.encode("utf-8")):
            actions.append(("adopt", rel, text, meta, None))
        else:
            actions.append(("skip", rel, text, meta, "not written by this installer; left alone"))

    print(f"install: skill stubs in {claude / 'skills'}" + (" (dry run, nothing written)" if dry_run else ""))
    for act, rel, _, _, why in actions:
        print(f"  {act:<8} {rel}" + (f"  ({why})" if why else ""))
    if not [a for a in actions if a[0] != "skip"]:
        print("  everything current")
    if dry_run:
        return 0
    for act, rel, text, meta, _ in actions:
        if act == "skip":
            continue
        dest = claude / rel
        if act != "adopt":
            dest.parent.mkdir(exist_ok=True, parents=True)
            with open(dest, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
        old = items.get(rel, {})
        items[rel] = {"kind": "file", "stub": True, "sha256": digest(dest),
                      "engine": engine.resolve().as_posix(), "source": meta["source"],
                      "version": meta["version"], "description": meta["description"],
                      "installed": old.get("installed", today()), "updated": today()}
        if act == "adopt" or old.get("adopted"):
            items[rel]["adopted"] = True
    write_json(claude / HOME_RECORD, record)
    print(f"install: recorded in {claude / HOME_RECORD}")
    return 0


def main(argv):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("target", nargs="?", help="folder for the new brain")
    p.add_argument("--engine", help="engine clone to copy from (default: the repo that holds this script)")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--no-start", action="store_true", help="do not run core/scripts/start.py after the copy")
    p.add_argument("--answers", help="answers JSON passed to start.py")
    p.add_argument("--force", action="store_true",
                   help="target: back up, then overwrite clashing files; --claude-home: back up and replace files not put there")
    p.add_argument("--claude-home", action="store_true", help="copy commands and skills into ~/.claude")
    yn = p.add_mutually_exclusive_group()
    yn.add_argument("--yes", action="store_true",
                    help="with --claude-home: the owner said yes to writing in ~/.claude; record it and copy")
    yn.add_argument("--no", action="store_true",
                    help="with --claude-home: the owner said no; record it, write nothing, do not ask again")
    yn.add_argument("--ask", action="store_true",
                    help="with --claude-home: ask again (exit 3 with the list) although a no is on record")
    p.add_argument("--brain", help="with --claude-home: the brain (default: the repo that holds this script); "
                                   "with --engine and no target: the brain whose § Skill triggers go in the stubs "
                                   "and whose layer skills get stubs too")
    p.add_argument("--config", help="with --brain alone: the config file ~/.claude/pm-brain.json points at "
                                    "(default <brain>/brain.config.json)")
    p.add_argument("--home", default=os.path.expanduser("~"),
                   help="the home folder whose .claude/ is written (default: yours); tests pass a temp one")
    args = p.parse_args(argv)

    if args.claude_home:
        brain = pathlib.Path(args.brain).resolve() if args.brain else repo_root()
        consent = "yes" if args.yes else "no" if args.no else "ask" if args.ask else None
        return claude_home(brain, pathlib.Path(args.home), args.dry_run, args.force, consent)
    if args.yes or args.no or args.ask:
        p.error("--yes, --no and --ask go with --claude-home")
    if not args.target and args.engine and args.brain:
        return skill_stubs(pathlib.Path(args.engine).expanduser().resolve(),
                           pathlib.Path(args.brain).expanduser().resolve(), pathlib.Path(args.home), args.dry_run)
    if not args.target and args.brain and not args.engine:
        brain = pathlib.Path(args.brain).expanduser().resolve()
        config = pathlib.Path(args.config).expanduser() if args.config else brain / "brain.config.json"
        if not config.is_absolute():
            config = brain / config
        return config_pointer(brain, config, pathlib.Path(args.home), args.dry_run, args.force)
    if not args.target:
        p.error("give a target folder, --claude-home, --brain <path>, or --engine <path> --brain <path>")
    engine = pathlib.Path(args.engine).resolve() if args.engine else repo_root()
    target = pathlib.Path(args.target).expanduser().resolve()
    code = install(engine, target, args.dry_run, args.force)
    if code or args.dry_run:
        return code
    if not args.no_start:
        code = run_start(target, args.answers, False)
        if code:
            print(f"install: start.py exited {code}; the copy is done, run it again with "
                  f"{python_cmd()} core/scripts/start.py in {target}", file=sys.stderr)
            return code
        print(f"\ninstall: the setup interview ran. Skipped questions: run {python_cmd()} core/scripts/start.py "
              "in the brain, or /start in Claude Code.")
    else:
        print(f"\ninstall: no setup interview (--no-start). Run it in the brain: {python_cmd()} core/scripts/start.py, "
              "or /start in Claude Code.")
    print()
    print(NEXT.format(target=target))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
