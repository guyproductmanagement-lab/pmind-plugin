#!/usr/bin/env python3
"""Compare each brain mod's version with the installed plugin, and reinstall on a mismatch.

Usage: mod_versions.py [--brain DIR] [--plugins FILE] [--fix]
       mod_versions.py --unbumped [--since REV] [--brain DIR]
  --brain    the brain root (default: the repo that holds this script)
  --plugins  Claude Code's installed plugin record (default: ~/.claude/plugins/installed_plugins.json)
  --fix      update every mismatched mod with `claude plugin update <mod>@<marketplace>`, then
             read the record again; a mod still on the old version gets a FAILED line

The mods are the plugins in <brain>/.claude-plugin/marketplace.json; each version is read from
<source>/.claude-plugin/plugin.json. A mod that is not installed is optional: one "not installed"
line, never a failure.

--unbumped: no installed record read; a mod whose files differ from REV (default
HEAD, so uncommitted changes) while its plugin.json version is the same as at REV gets a
"CHANGED, no version bump" line; a mod new since REV counts as bumped. Exit 1 on any such line.
Needs git; the brain must be a git repo.

Prints one line per mod: "same", "MISMATCH", "updated" or "FAILED: <why>", then a summary.
Exit 0 when every installed mod matches (or was updated), 1 on a mismatch left or a FAILED line,
4 when the brain has no marketplace. Python 3, standard library only.
"""
import argparse, json, pathlib, shutil, subprocess, sys

PASS, FAIL, SKIP = 0, 1, 4


def read_json(path):
    try:
        return json.loads(pathlib.Path(path).read_text("utf-8"))
    except (OSError, ValueError):
        return None


def brain_mods(brain):
    """(marketplace name, {mod: version}) from the brain's marketplace file."""
    market = read_json(brain / ".claude-plugin" / "marketplace.json")
    if not market:
        return None, {}
    mods = {}
    for entry in market.get("plugins", []):
        name, source = entry.get("name"), entry.get("source")
        if not name or not isinstance(source, str):
            continue
        meta = read_json(brain / source / ".claude-plugin" / "plugin.json") or {}
        mods[name] = entry.get("version") or meta.get("version")
    return market.get("name"), mods


def installed_versions(plugins_file, marketplace):
    """{mod: version} for the plugins installed from this marketplace."""
    record = read_json(plugins_file) or {}
    out = {}
    for key, rows in (record.get("plugins") or {}).items():
        name, _, market = key.partition("@")
        if market != marketplace:
            continue
        rows = rows if isinstance(rows, list) else [rows]
        if rows and isinstance(rows[0], dict):
            out[name] = rows[0].get("version")
    return out


def update(mod, marketplace):
    """Run the update; return an error line, or None when the command exited 0."""
    claude = shutil.which("claude")
    if not claude:
        return "no claude command on PATH"
    try:
        r = subprocess.run([claude, "plugin", "update", f"{mod}@{marketplace}"],
                           capture_output=True, text=True, timeout=300)
    except (OSError, subprocess.TimeoutExpired) as e:
        return str(e)
    if r.returncode != 0:
        last = (r.stderr or r.stdout or "").strip().splitlines()
        return f"exit {r.returncode}: {last[-1] if last else 'no output'}"
    return None


def git_out(brain, *args):
    r = subprocess.run(["git", "-C", str(brain), *args], capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    return r.returncode, r.stdout


def version_at(brain, rev, rel):
    code, text = git_out(brain, "show", f"{rev}:{rel}")
    if code:
        return None
    try:
        return json.loads(text).get("version")
    except (ValueError, AttributeError):
        return None


def unbumped(brain, since):
    """Mods changed since `since` (commits and the working tree) with the same version."""
    code, _ = git_out(brain, "rev-parse", "--verify", "--quiet", f"{since}^{{commit}}")
    if code:
        print(f"--unbumped: {since} is not a commit in {brain}")
        return FAIL
    market = read_json(brain / ".claude-plugin" / "marketplace.json")
    if not market:
        print(f"no .claude-plugin/marketplace.json in {brain}: no mods to compare")
        return SKIP
    bad = ok = 0
    for entry in market.get("plugins", []):
        name, source = entry.get("name"), entry.get("source")
        if not name or not isinstance(source, str):
            continue
        rel = source[2:] if source.startswith("./") else source
        pj = f"{rel}/.claude-plugin/plugin.json"
        _c, changed = git_out(brain, "diff", "--name-only", since, "--", rel)
        _c, untracked = git_out(brain, "ls-files", "--others", "--exclude-standard", "--", rel)
        files = [f for f in (changed + untracked).splitlines() if f.strip()]
        now = (read_json(brain / pj) or {}).get("version")
        then = version_at(brain, since, pj)
        if files and then is not None and now == then:
            bad += 1
            print(f"{name}: CHANGED, no version bump ({now}; {len(files)} file(s) differ from {since}, "
                  f"first {files[0]})")
        else:
            ok += 1
            print(f"{name}: " + ("unchanged" if not files else f"bumped {then} -> {now}" if then else f"new ({now})"))
    print(f"{ok} fine, {bad} changed with no version bump since {since}")
    return FAIL if bad else PASS


def main(argv=None, updater=update):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--brain", default=str(pathlib.Path(__file__).resolve().parents[2]))
    p.add_argument("--plugins", default=str(pathlib.Path.home() / ".claude" / "plugins" / "installed_plugins.json"))
    p.add_argument("--fix", action="store_true")
    p.add_argument("--unbumped", action="store_true", help="list mods changed since --since with no version bump")
    p.add_argument("--since", default="HEAD", help="with --unbumped: the commit to compare with (default HEAD)")
    a = p.parse_args(argv)
    brain = pathlib.Path(a.brain).resolve()
    if a.unbumped:
        return unbumped(brain, a.since)
    marketplace, mods = brain_mods(brain)
    if not marketplace:
        print(f"no .claude-plugin/marketplace.json in {brain}: no mods to compare")
        return SKIP
    have = installed_versions(a.plugins, marketplace)
    mismatched, failed, updated, same, absent = [], [], [], 0, 0
    for mod, want in sorted(mods.items()):
        got = have.get(mod)
        if mod not in have:
            absent += 1
            print(f"{mod}: not installed")
        elif got == want:
            same += 1
            print(f"{mod}: same ({want})")
        else:
            mismatched.append(mod)
            print(f"{mod}: MISMATCH installed {got}, brain {want}")
    if a.fix and mismatched:
        for mod in mismatched:
            err = updater(mod, marketplace)
            if err:
                failed.append(mod)
                print(f"FAILED: {mod} reinstall: {err}")
        after = installed_versions(a.plugins, marketplace)
        for mod in mismatched:
            if mod in failed:
                continue
            if after.get(mod) == mods[mod]:
                updated.append(mod)
                print(f"{mod}: updated to {mods[mod]}")
            else:
                failed.append(mod)
                print(f"FAILED: {mod} reinstall: still {after.get(mod)}, brain {mods[mod]}")
    left = [m for m in mismatched if m not in updated and m not in failed]
    print(f"{same} same, {len(updated)} updated, {len(left)} mismatched, {len(failed)} failed, {absent} not installed")
    return FAIL if (left or failed) else PASS


if __name__ == "__main__":
    raise SystemExit(main())
