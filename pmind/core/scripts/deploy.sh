#!/usr/bin/env bash
# Deploy a brain from a fresh clone of pmind: the brain/ folder becomes the repo root, and the
# public repo becomes the "upstream" remote, so your brain can never push to it.
#   git clone https://github.com/guyproductmanagement-lab/pmind my-brain
#   cd my-brain && bash brain/core/scripts/deploy.sh
# Upgrades: docs/install.md § Upgrade.
# Needs git with your name and email set. No Python needed.
set -euo pipefail
# Windows cannot move a folder while bash reads a script inside it: run from a temp copy.
if [ -z "${PMIND_DEPLOY_COPY:-}" ]; then
  copy="$(mktemp)"; cp "$0" "$copy"
  PMIND_DEPLOY_COPY="$copy" exec bash "$copy" "$@"
fi
trap 'rm -f "$PMIND_DEPLOY_COPY"' EXIT
root="$(git rev-parse --show-toplevel 2>/dev/null)" || { echo "deploy: run this inside the pmind clone" >&2; exit 1; }
cd "$root"
if [ ! -f brain/AGENTS.md ]; then
  [ -f AGENTS.md ] && { echo "deploy: already deployed; open Claude Code here"; exit 0; }
  echo "deploy: no brain/ folder here; run this in a fresh clone of pmind" >&2; exit 1
fi
if [ -n "$(git status --porcelain)" ]; then
  echo "deploy: the clone has changes; run this in a fresh clone" >&2; exit 1
fi
git config user.email >/dev/null || { echo "deploy: set your git name and email first (docs/install.md § Prerequisites)" >&2; exit 1; }
if git remote get-url origin >/dev/null 2>&1 && ! git remote get-url upstream >/dev/null 2>&1; then
  git remote rename origin upstream
  git branch --unset-upstream 2>/dev/null || true
fi
git rm -q README.md
shopt -s dotglob nullglob
for f in brain/*; do git mv "$f" .; done
rmdir brain 2>/dev/null || true
git commit -q -m "Deploy the brain: brain/ becomes the root"
echo "deploy: done. Your brain is $root"
echo "Next: open Claude Code here (claude), paste a call and say \"ingest this\". /start sets it up for you."
