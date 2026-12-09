#!/usr/bin/env python3
"""Upgrade a PM Brain to a newer engine: engine-owned files only, diff first, backup kept.

  python3 core/scripts/upgrade.py <brain> <engine>              show the plan and every diff, ask, then apply
  python3 core/scripts/upgrade.py <brain> <engine> --dry-run    show the plan and diffs, write nothing
  python3 core/scripts/upgrade.py <brain> <engine> --yes        apply without asking
  python3 core/scripts/upgrade.py <brain> <engine> --theirs AGENTS.md   take the engine copy of a conflict
  python3 core/scripts/upgrade.py <brain> <engine> --theirs all         take the engine copy of every conflict,
                                                                   except a skill's SKILL.md (name each one)
  python3 core/scripts/upgrade.py <brain> <engine> --merged AGENTS.md   you merged it by hand; stop flagging it

<engine> is a fresh clone (or fast-forwarded copy) of the engine. Who owns what is in the engine's
core/installer/manifest.json: owner-owned paths (company/, personal/, knowledge/, decisions/, source/,
drafts/, notes/, archive/, self/, INDEX.md, .claude/commands/lessons/, every lessons.md, and the
stress skill's runs.md and checks/) are never changed or deleted. A file the brain does not have
yet is created, owner-owned or not, so a new skill arrives with its lessons.md.

A skill moves a lesson it saw twice into its own SKILL.md (core/skills/_learn.md). So when you and the
engine both changed a core/skills/<name>/SKILL.md, the conflict may hold learned steps: it is flagged as
such, kept, and never taken by --theirs all. Copy your learned steps into the engine copy under
.pm-brain/incoming/, put that in place, then run --merged <path>; or name it in --theirs to drop them.

Engine-owned files, by what changed since install (hashes in <brain>/.pm-brain/install.json):
  only the engine changed   updated
  only you changed it       kept, nothing to do
  both changed              conflict: yours kept, the engine copy saved under .pm-brain/incoming/
  the engine dropped it     removed if you never edited it, else kept
Every file changed or removed is first copied to <brain>/.pm-brain/backups/<time>/.
Commit the brain before you upgrade, so git shows and can undo the whole step.
"""
import argparse, difflib, pathlib, re, shutil, subprocess, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import install as lib  # noqa: E402


def vtuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", v or "0"))


def changelog_since(engine, version):
    f = next((p for p in (engine / "docs" / "CHANGELOG.md", engine / "CHANGELOG.md") if p.is_file()), None)
    if f is None:
        return []
    out, keep = [], False
    for line in f.read_text("utf-8").splitlines():
        m = re.match(r"^##\s+\[?(\d+\.\d+\.\d+)", line)
        if m:
            keep = version is None or vtuple(m.group(1)) > vtuple(version)
        if keep:
            out.append(line)
    return out


def text_of(path):
    data = path.read_bytes()
    if b"\0" in data:
        return None
    return data.decode("utf-8", "replace").replace("\r\n", "\n").splitlines(keepends=True)


def show_diff(old, new, rel):
    a = text_of(old) if old and old.is_file() else []
    b = text_of(new) if new and new.is_file() else []
    if a is None or b is None:
        print(f"    (binary file {rel})")
        return
    for line in difflib.unified_diff(a, b, f"brain/{rel}", f"engine/{rel}"):
        print("    " + line.rstrip("\n"))


def learns(rel):
    """A skill's SKILL.md: the skill writes learned steps into it."""
    parts = rel.split("/")
    return len(parts) == 4 and parts[:2] == ["core", "skills"] and parts[3] == "SKILL.md"


# The engine folders that moved from the root into core/ (CHANGELOG: Move the engine folders into core/).
MOVED = ("scripts", "skills", "rules", "mods", "installer", "templates", "evals")


def layout_moves(brain, engine):
    """The old root folders this brain still has where the engine now keeps core/<folder>."""
    return [d for d in MOVED if (engine / "core" / d).is_dir() and (brain / d).is_dir()
            and not (brain / "core" / d).exists()]


def moved_rel(rel, moves):
    """A record path under an old root folder, as it reads after the move into core/."""
    top = rel.split("/", 1)[0]
    return f"core/{rel}" if top in moves else rel


def old_place(brain, moves):
    """Where a core/<folder> path sits in this brain before its move: the old root folder."""
    def at(rel):
        parts = rel.split("/", 2)
        if len(parts) > 2 and parts[0] == "core" and parts[1] in moves:
            return brain / parts[1] / parts[2]
        return brain / rel
    return at


def takes_theirs(rel, theirs):
    return rel in theirs or ("all" in theirs and not learns(rel))


def plan(brain, engine, manifest, state, theirs, merged, at=None):
    at = at or (lambda rel: brain / rel)
    files = lib.engine_files(engine, manifest)
    base = dict(state.get("files", {})) if state else {}
    seeds = dict(state.get("seeds", {})) if state else {}
    for rel, was in seeds.items():  # a seed the manifest now makes engine-owned: its install copy is the base
        if not lib.is_owner_owned(rel, manifest):
            base.setdefault(rel, was)
    acts = []  # (action, rel, note)
    for rel in files:
        src, dst = engine / rel, at(rel)
        new = lib.digest(src)
        if dst.is_symlink():
            acts.append(("keep", rel, "a symlink in the brain; never written through"))
            continue
        cur = lib.digest(dst) if dst.is_file() else None
        if lib.is_owner_owned(rel, manifest):
            if cur is None and not dst.exists():
                acts.append(("add", rel, "owner-owned, new in the engine"))
            elif seeds.get(rel) and seeds[rel] != new and cur != new:
                acts.append(("owner", rel, "owner-owned: the engine's starting copy changed; compare by hand"))
            continue
        was = base.get(rel)
        if cur is None:
            if dst.exists():
                acts.append(("keep", rel, "a folder in the brain where the engine has a file"))
            elif was is None:
                acts.append(("add", rel, "new in the engine"))
            elif takes_theirs(rel, theirs):
                acts.append(("add", rel, "you deleted it; restored on --theirs"))
            else:
                acts.append(("gone", rel, "you deleted it; not restored (--theirs restores it)"))
            continue
        if cur == new:
            acts.append(("same", rel, None))
        elif rel in merged:
            acts.append(("merged", rel, "marked merged by hand"))
        elif was is not None and cur == was:
            acts.append(("update", rel, None))
        elif was is not None and new == was:
            acts.append(("mine", rel, "your edits; engine unchanged"))
        elif takes_theirs(rel, theirs):
            acts.append(("update", rel, "conflict, engine copy taken (--theirs)" +
                         ("; your learned steps are in the backup" if learns(rel) else "")))
        else:
            why = "both changed" if was is not None else "no install record to tell your edits from engine changes"
            if learns(rel):
                why += "; may hold steps the skill learned, so --theirs all skips it: merge, or name it"
            acts.append(("conflict", rel, why))
    listed = set(files)
    for rel, was in base.items():
        if rel in listed or lib.is_owner_owned(rel, manifest):
            continue
        dst = at(rel)
        if not dst.is_file():
            acts.append(("forget", rel, None))
        elif lib.digest(dst) == was:
            acts.append(("remove", rel, "dropped from the engine"))
        else:
            acts.append(("orphan", rel, "dropped from the engine; you edited it, so it stays"))
    return acts


LABEL = {
    "add": "add", "update": "update", "remove": "remove", "conflict": "CONFLICT", "owner": "review",
    "orphan": "kept", "gone": "skipped", "mine": "kept", "keep": "kept", "merged": "merged",
}


def git_dirty(brain):
    if not (brain / ".git").exists() or not shutil.which("git"):
        return False
    r = subprocess.run(["git", "-C", str(brain), "status", "--porcelain"], capture_output=True, text=True)
    return r.returncode == 0 and bool(r.stdout.strip())


def main(argv):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("brain")
    p.add_argument("engine")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--yes", action="store_true", help="apply without asking")
    p.add_argument("--theirs", action="append", default=[], metavar="PATH",
                   help="take the engine copy of this conflict; 'all' for every conflict")
    p.add_argument("--merged", action="append", default=[], metavar="PATH",
                   help="you merged this conflict by hand; record the engine copy as its base")
    p.add_argument("--no-diff", action="store_true", help="list the plan without the diffs")
    args = p.parse_args(argv)

    brain = pathlib.Path(args.brain).expanduser().resolve()
    engine = pathlib.Path(args.engine).expanduser().resolve()
    if not lib.is_brain(brain):
        print(f"upgrade: {brain} is not a brain (no AGENTS.md or CLAUDE.md, and company/COMPANY.md)", file=sys.stderr)
        return 2
    if brain == engine:
        print("upgrade: brain and engine are the same folder", file=sys.stderr)
        return 2
    manifest = lib.load_manifest(engine)
    state = lib.load_state(brain)
    theirs = {t.replace("\\", "/") for t in args.theirs}
    merged = {m.replace("\\", "/") for m in args.merged}
    old_v, new_v = (state or {}).get("engine_version"), lib.read_version(engine)
    print(f"upgrade: {brain}")
    print(f"  engine {old_v or '(unknown)'} -> {new_v or '(no VERSION)'} from {engine}")
    if state is None:
        print("  No .pm-brain/install.json: this brain predates install records, so every engine file that")
        print("  differs shows as a conflict. Read the diffs, then take them with --theirs all or one by one.")
        print("  --theirs all leaves each core/skills/<name>/SKILL.md conflict alone: it may hold learned steps.")
    if git_dirty(brain):
        print("  The brain has uncommitted changes; commit first so git can undo the upgrade.")
    notes = changelog_since(engine, old_v)
    if notes:
        print("\n== What changed (docs/CHANGELOG.md)")
        for line in notes:
            print("  " + line)

    moves = layout_moves(brain, engine)
    if moves:
        print("\n== Move into core/" + (" (dry run, nothing moved)" if args.dry_run else ""))
        for d in moves:
            print(f"  move      {d}/ -> core/{d}/  (your files in it, lessons.md too, move along)")
        for key in ("files", "seeds"):
            if state and key in state:
                state[key] = {moved_rel(r, moves): v for r, v in state[key].items()}
    at = old_place(brain, moves)  # the plan reads each file where it is now; the move comes after the yes

    acts = plan(brain, engine, manifest, state, theirs, merged, at)
    shown = [a for a in acts if a[0] in LABEL]
    print("\n== Plan" + (" (dry run, nothing written)" if args.dry_run else ""))
    if not shown:
        print("  nothing to do: every engine-owned file matches the engine")
    for act, rel, note in shown:
        print(f"  {LABEL[act]:<9} {rel}" + (f"  ({note})" if note else ""))
        if not args.no_diff and act in ("update", "conflict", "remove", "owner", "orphan"):
            show_diff(brain / rel, engine / rel if act != "remove" else None, rel)
    counts = {}
    for act, _, _ in acts:
        counts[act] = counts.get(act, 0) + 1
    summary = ", ".join(f"{counts[k]} {LABEL.get(k, k)}" for k in
                        ("add", "update", "remove", "conflict", "owner", "mine", "orphan", "gone") if counts.get(k))
    print(f"\n  {summary or 'no changes'}")
    writes = [a for a in acts if a[0] in ("add", "update", "remove")]
    side = [a for a in acts if a[0] in ("conflict", "owner")]
    if args.dry_run:
        return 0
    if (writes or side or merged or moves) and not args.yes:
        if not sys.stdin.isatty():
            print("upgrade: not applied. Re-run with --yes to apply, or --dry-run to only look.")
            return 1
        try:
            got = input("\nApply? [y/N] ").strip().lower()
        except EOFError:
            got = ""
        if got not in ("y", "yes"):
            print("upgrade: nothing written.")
            return 0

    if moves:
        (brain / "core").mkdir(exist_ok=True)
        for d in moves:
            shutil.move(str(brain / d), str(brain / "core" / d))
        print(f"upgrade: moved {', '.join(d + '/' for d in moves)} into core/")

    stamp = lib.now_stamp()
    backup = brain / lib.STATE_DIR / "backups" / stamp
    incoming = brain / lib.STATE_DIR / "incoming" / stamp
    if state is None:
        state = {"engine_version": old_v, "installed": None, "files": {}, "seeds": {}, "history": []}
    sf = brain / lib.STATE_DIR / lib.STATE_FILE
    if sf.is_file():
        (backup / lib.STATE_DIR).mkdir(exist_ok=True, parents=True)
        shutil.copy2(sf, backup / lib.STATE_DIR / lib.STATE_FILE)
    files, seeds = state.setdefault("files", {}), state.setdefault("seeds", {})
    for rel in [r for r in files if lib.is_owner_owned(r, manifest)]:
        seeds.setdefault(rel, files.pop(rel))  # now owner-owned in the manifest
    for rel in [r for r in seeds if not lib.is_owner_owned(r, manifest)]:
        files.setdefault(rel, seeds.pop(rel))  # now engine-owned in the manifest
    for act, rel, _ in acts:
        src, dst = engine / rel, brain / rel
        owner = lib.is_owner_owned(rel, manifest)
        if act in ("update", "remove") and dst.is_file():
            (backup / rel).parent.mkdir(exist_ok=True, parents=True)
            shutil.copy2(dst, backup / rel)
        if act in ("add", "update"):
            if owner and dst.exists():
                continue  # never overwrite an owner-owned file
            dst.parent.mkdir(exist_ok=True, parents=True)
            shutil.copy2(src, dst)
            (seeds if owner else files)[rel] = lib.digest(dst)
        elif act == "remove":
            dst.unlink()
            files.pop(rel, None)
        elif act == "forget":
            files.pop(rel, None)
        elif act in ("same", "merged"):
            files[rel] = lib.digest(src)
        elif act in ("conflict", "owner"):
            (incoming / rel).parent.mkdir(exist_ok=True, parents=True)
            shutil.copy2(src, incoming / rel)
    state["engine_version"] = new_v
    state["engine"] = engine.as_posix()
    state.setdefault("history", []).append({"date": lib.today(), "action": "upgrade", "from": old_v, "version": new_v})
    lib.write_state(brain, state)
    print(f"\nupgrade: {len(writes)} file(s) written" + (f"; backup in {backup}" if backup.exists() else ""))
    if side:
        print(f"upgrade: {len(side)} file(s) to merge by hand; engine copies in {incoming}")
        print("  After merging one, run again with --merged <path>; or take the engine copy with --theirs <path>.")
    print("Next: bash core/scripts/selftest.sh, then commit.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
