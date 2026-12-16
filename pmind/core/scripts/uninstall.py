#!/usr/bin/env python3
"""Remove what a PM Brain put in ~/.claude. Never touches the brain folder itself.

  python3 core/scripts/uninstall.py              remove this brain's files from ~/.claude
  python3 core/scripts/uninstall.py --dry-run    list what would go, remove nothing
  python3 core/scripts/uninstall.py --brain DIR  for another brain
  python3 core/scripts/uninstall.py --force      also remove files edited since install

What it removes, and only when it belongs to this brain:
  - each command and skill recorded in ~/.claude/pm-brain-installs.json (written by
    install.py --claude-home); a file edited since install stays unless --force
  - a file that install.py --force replaced gets its backup put back
  - a file that was already there, identical, when install ran (recorded as adopted) stays
  - a symlink is unlinked; what it points at is never touched
  - ~/.claude/pm-brain-root, when it points at this brain
  - ~/.claude/pm-brain.json (make_config.py --register), when it points at this brain
  - with no record (copies made before records existed): commands and skills byte-equal to the
    brain's own copy
It also clears the yes that install.py --claude-home recorded in <brain>/.pm-brain/claude-home-consent,
so the next install.py --claude-home asks before it writes to ~/.claude again; a recorded no stays.
Mods are Claude Code plugins; it prints the commands that remove them.
Plain Python 3, standard library only. On Windows use py -3.
"""
import argparse, json, os, pathlib, shutil, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import install as lib  # noqa: E402

MODS_HINT = """\
Mods, if you installed any (Claude Code plugins, not files in the brain):
  claude plugin list
  claude plugin uninstall <mod>@pmind   one per mod you installed
  claude plugin marketplace remove pmind"""


def parked_keys(path):
    """True when a pm-brain.json holds brain config values parked by core/scripts/gates.py."""
    try:
        return bool(json.loads(path.read_text("utf-8")).get("gatesOff"))
    except (ValueError, AttributeError, OSError):
        return False


def points_here(path, brain):
    """True when a pointer file names this brain or a file inside it."""
    if not path.is_file():
        return False
    text = path.read_text("utf-8").strip()
    if path.suffix == ".json":
        try:
            text = json.loads(text).get("brainConfig", "")
        except (ValueError, AttributeError):
            return False
    if not text:
        return False
    return lib.inside(pathlib.Path(text), brain)


def remove(path, claude, brain):
    if not lib.inside(path, claude) or lib.inside(path, brain) or lib.inside(brain, path):
        raise SystemExit(f"uninstall: refusing to remove {path}: outside ~/.claude or part of the brain")
    if path.is_symlink():
        path.unlink()  # the link only; never what it points at
    elif path.is_dir():
        shutil.rmtree(path)
    elif path.exists():
        path.unlink()
        folder = path.parent  # a skill stub's folder, ~/.claude/skills/<name>/, goes when empty
        if folder.parent == claude / "skills" and folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()


def main(argv):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--brain", help="the brain (default: the repo that holds this script)")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--force", action="store_true", help="also remove files edited since install")
    p.add_argument("--home", help=argparse.SUPPRESS)  # tests; default CLAUDE_CONFIG_DIR, else ~/.claude
    args = p.parse_args(argv)

    brain = pathlib.Path(args.brain).expanduser().resolve() if args.brain else lib.repo_root()
    claude = lib.claude_dir(args.home).resolve()
    record = lib.load_record(claude)
    key = lib.brain_key(brain)
    entry = record.get("brains", {}).get(key)
    plan = []  # (action, rel, note)

    if entry:
        for rel, item in sorted(entry.get("items", {}).items()):
            path = claude / rel
            kind = item.get("kind", "file")
            cur = lib.hash_of(path, kind)
            restore = item.get("restore")
            if cur is None:
                plan.append(("forget", rel, "already gone"))
            elif item.get("adopted"):
                plan.append(("forget", rel, "was there before install and identical; left in place"))
            elif rel == lib.ROOT_POINTER and not points_here(path, brain):
                plan.append(("forget", rel, "now points at another brain; left in place"))
            elif rel == lib.CONFIG_POINTER and points_here(path, brain) and not args.force:
                # The gate picker (core/scripts/gates.py) writes its answers here, so a changed hash is
                # not an edit; parked brain config keys are, and are never dropped silently.
                if parked_keys(path):
                    plan.append(("keep", rel, "holds brain config keys of gates turned off; turn them on "
                                 "with core/scripts/gates.py set <id> on, or --force removes it"))
                else:
                    plan.append(("remove", rel, f"then restore {restore}" if restore else None))
            elif cur != item.get("sha256") and not args.force:
                plan.append(("keep", rel, "edited since install; --force removes it"))
            else:
                plan.append(("remove", rel, f"then restore {restore}" if restore else None))
    else:
        for rel, kind, src in lib.claude_sources(brain):
            path = claude / rel
            cur = lib.hash_of(path, kind)
            if cur is None:
                continue
            if cur == lib.hash_of(src, kind):
                plan.append(("remove", rel, "no record; same as the brain copy"))
            else:
                plan.append(("keep", rel, "no record and differs from the brain copy; remove by hand if it is yours"))
        if points_here(claude / lib.ROOT_POINTER, brain):
            plan.append(("remove", lib.ROOT_POINTER, "points at this brain"))
    if points_here(claude / lib.CONFIG_POINTER, brain) and not any(r == lib.CONFIG_POINTER for _, r, _ in plan):
        plan.append(("remove", lib.CONFIG_POINTER, "written by make_config.py --register"))

    print(f"uninstall: {claude} for brain {brain}" + (" (dry run, nothing removed)" if args.dry_run else ""))
    for act, rel, note in plan:
        print(f"  {act:<7} {rel}" + (f"  ({note})" if note else ""))
    if not plan:
        print("  nothing of this brain's is there")
    if not args.dry_run:
        items = entry.get("items", {}) if entry else {}
        for act, rel, _ in plan:
            if act == "keep":
                continue
            path = claude / rel
            if act == "remove":
                remove(path, claude, brain)
            restore = items.get(rel, {}).get("restore")
            if act == "remove" and restore and (claude / restore).exists():
                src = claude / restore
                if src.is_dir():
                    shutil.copytree(src, path)
                else:
                    path.parent.mkdir(exist_ok=True, parents=True)
                    shutil.copy2(src, path)
                print(f"  restored {rel} from {restore}")
            items.pop(rel, None)
        if entry is not None:
            if items:
                entry["items"] = items
            else:
                record["brains"].pop(key, None)
            rec = claude / lib.HOME_RECORD
            if record["brains"]:
                lib.write_json(rec, record)
            elif rec.exists():
                rec.unlink()
                print(f"  removed {lib.HOME_RECORD} (no brain left in it)")
        if (lib.read_consent(brain) or {}).get("answer") == "yes":
            lib.consent_path(brain).unlink()
            print(f"  cleared the yes in {lib.consent_path(brain)}; the next install.py --claude-home asks before it writes here")
    elif (lib.read_consent(brain) or {}).get("answer") == "yes":
        print(f"  clear   {lib.consent_path(brain)}  (the yes; the next install.py --claude-home asks first)")
    print(f"\nYour files in {brain} are untouched; delete the folder yourself if you want it gone.")
    if (claude / lib.BACKUPS).is_dir():
        print(f"Backups made by install.py stay in {claude / lib.BACKUPS}.")
    print(MODS_HINT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
