#!/usr/bin/env bash
# Build the pmind plugin repo from this brain, as committed: brain/ copied in as the pmind plugin
# (pmind/), the plugin's own files from core/installer/plugin/, and one marketplace file at the root
# listing pmind and the mods. Run it after every pmind commit that should reach the plugin.
#   bash brain/core/scripts/plugin_copy.sh <plugin repo folder>
set -euo pipefail
bs='\'; src="${BASH_SOURCE[0]//"$bs"//}"; here="${src%/*}"; [ "$here" = "$src" ] && here=.
root="$(git -C "$here" rev-parse --show-toplevel)"
out="${1:?usage: plugin_copy.sh <plugin repo folder>}"
git -C "$out" rev-parse --git-dir >/dev/null 2>&1 || { echo "plugin_copy: $out is not a git repo" >&2; exit 1; }
git -C "$root" cat-file -e HEAD:brain/AGENTS.md || { echo "plugin_copy: run it from pmind, which keeps the brain in brain/" >&2; exit 1; }
git -C "$out" rm -r -q -f --ignore-unmatch -- pmind .claude-plugin README.md LICENSE
p="$out/pmind"
mkdir -p "$p"
git -C "$root" archive HEAD:brain | tar -x -C "$p"
kit="$p/core/installer/plugin"
mv "$p/.claude-plugin/marketplace.json" "$out/marketplace.tmp"
cp "$kit/plugin.json" "$kit/icon.png" "$p/.claude-plugin/"
cp -r "$kit/hooks" "$p/hooks"
cp -r "$kit/commands" "$p/commands"
cp "$kit/README.md" "$out/README.md"
rm -r "$kit"
cp "$root/LICENSE" "$p/LICENSE"
mkdir -p "$out/.claude-plugin"
# The mods marketplace, moved under pmind/ and opened with the pmind plugin itself.
sed -e '0,/"name": "pmind"/s//"name": "pmind-plugin"/' \
    -e 's#"description": "The pmind mods: [^"]*"#"description": "pmind, the PM brain, and its optional session add-ons."#' \
    -e 's#"source": "\./core/mods/#"source": "./pmind/core/mods/#' \
    -e '0,/"plugins": \[/s//"plugins": [\n    {\n      "name": "pmind",\n      "source": ".\/pmind",\n      "description": "The PM brain: \/pmind:deploy sets it up in your folder, then every command, skill and helper agent works there."\n    },/' \
    "$out/marketplace.tmp" > "$out/.claude-plugin/marketplace.json"
rm "$out/marketplace.tmp"
git -C "$out" add -A
echo "plugin_copy: built $out from pmind $(git -C "$root" rev-parse --short HEAD)"
