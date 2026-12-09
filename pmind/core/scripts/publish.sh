#!/usr/bin/env bash
# Publish pmind, then the pmind plugin, in one run.
# 1. Each local commit not yet public is copied onto origin/main with the same files and message.
#    The local history itself never goes out.
# 2. Leak scan on what goes out: home paths, and as whole words the terms in every file that
#    git config pmind.leakTerms names in this clone (git config --add pmind.leakTerms <file>).
# 3. Push, and move the local "public" branch to it.
# 4. Rebuild the plugin repo with plugin_copy.sh, commit it, push it.
#   bash brain/core/scripts/publish.sh [plugin repo folder]    (default: pmind-plugin next to pmind)
set -euo pipefail
bs='\'; src="${BASH_SOURCE[0]//"$bs"//}"; here="${src%/*}"; [ "$here" = "$src" ] && here=.
root="$(git -C "$here" rev-parse --show-toplevel)"
plugin="${1:-$root/../pmind-plugin}"
cd "$root"
fail() { echo "publish: $*" >&2; exit 1; }
git cat-file -e HEAD:brain/AGENTS.md 2>/dev/null || fail "run it from pmind, which keeps the brain in brain/"
[ -z "$(git status --porcelain --untracked-files=no)" ] || fail "commit your changes first"
git fetch -q origin
public="$(git rev-parse origin/main)"
tree="$(git rev-parse "origin/main^{tree}")"
base="$(git log --format='%H %T' main | awk -v t="$tree" '$2==t{print $1; exit}')"
[ -n "$base" ] || fail "no local commit has the files public main has; line them up by hand once"
commits="$(git log --reverse --format=%H "$base..main")"
if [ -n "$commits" ]; then
  added="$(git diff "$base" main | grep '^+' || true)"
  files="$(git config --get-all pmind.leakTerms || true)"
  if [ -n "$files" ]; then
    while IFS= read -r f; do
      [ -s "$f" ] || fail "pmind.leakTerms names $f, which is missing or empty"
      hits="$(grep -v -E '^\s*(#|$)' "$f" | grep -i -w -F -f - <<<"$added" || true)"
      [ -z "$hits" ] || { printf '%s\n' "$hits" | head -5 >&2; fail "leak terms from $f in what would go out; nothing pushed"; }
    done <<<"$files"
  else
    echo "publish: no pmind.leakTerms set, so only home paths are checked"
  fi
  homes="$(grep -E '[A-Za-z]:[\\/]+Users[\\/]+[A-Za-z0-9._-]+|/(c/)?(Users|home)/[A-Za-z0-9._-]+' <<<"$added" | grep -v -E '(Users|home)[\\/]+(you|me|user|username|name|runner|<)' || true)"
  [ -z "$homes" ] || { printf '%s\n' "$homes" | head -5 >&2; fail "home paths in what would go out; nothing pushed"; }
  prev="$public"
  for c in $commits; do
    prev="$(git log -1 --format=%B "$c" | GIT_AUTHOR_NAME="$(git log -1 --format=%an "$c")" \
      GIT_AUTHOR_EMAIL="$(git log -1 --format=%ae "$c")" GIT_AUTHOR_DATE="$(git log -1 --format=%aI "$c")" \
      GIT_COMMITTER_NAME="$(git log -1 --format=%an "$c")" GIT_COMMITTER_EMAIL="$(git log -1 --format=%ae "$c")" \
      git commit-tree "$c^{tree}" -p "$prev")"
  done
  [ -z "$(git diff "$prev" main)" ] || fail "the copied commits do not match main's files; nothing pushed"
  git push -q origin "$prev:refs/heads/main"
  git branch -f public "$prev"
  echo "publish: pmind $(git rev-parse --short "$public")..$(git rev-parse --short "$prev"), $(wc -w <<<"$commits") commit(s)"
else
  echo "publish: pmind is already public"
fi
bash "$root/brain/core/scripts/plugin_copy.sh" "$plugin"
if git -C "$plugin" diff --cached --quiet; then
  echo "publish: the plugin is already up to date"
else
  git -C "$plugin" commit -q -m "pmind plugin, built from pmind $(git rev-parse --short HEAD)"
  git -C "$plugin" push -q origin main
  echo "publish: plugin $(git -C "$plugin" rev-parse --short HEAD) pushed"
fi
