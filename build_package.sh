#!/usr/bin/env bash
# Builds the installable Blender add-on package for Game Architect.
#
# Copies the game_level_architect/ package (modules + Textures/) and LICENSE
# into dist/, matching what Blender's "Install from Disk" expects, then zips it. Run from anywhere;
# paths are resolved relative to this script's own location.
#
# Usage: ./build_package.sh

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC_PKG="$SCRIPT_DIR/game_level_architect"
SRC_TEXTURES="$SRC_PKG/Textures"
SRC_LICENSE="$SCRIPT_DIR/LICENSE"
SRC_CHANGELOG="$SCRIPT_DIR/CHANGELOG.md"
SRC_README="$SCRIPT_DIR/README.md"
SRC_SCREENSHOT="$SCRIPT_DIR/screenshot.png"

DIST_DIR="$SCRIPT_DIR/dist"
PKG_NAME="game_level_architect"
PKG_DIR="$DIST_DIR/$PKG_NAME"
ZIP_PATH="$DIST_DIR/$PKG_NAME.zip"

for required in "$SRC_PKG/__init__.py" "$SRC_TEXTURES" "$SRC_LICENSE" "$SRC_CHANGELOG" "$SRC_README" "$SRC_SCREENSHOT"; do
    if [ ! -e "$required" ]; then
        echo "ERROR: missing $required" >&2
        exit 1
    fi
done

echo "Building package from: $SRC_PKG"

# Clean rebuild -- avoids stale files (e.g. a texture removed from Textures/
# since the last build) lingering in the package.
rm -rf "$PKG_DIR" "$ZIP_PATH"
mkdir -p "$PKG_DIR/Textures"

cp "$SRC_PKG"/*.py "$PKG_DIR/"
cp "$SRC_LICENSE" "$PKG_DIR/LICENSE"
cp "$SRC_TEXTURES"/*.png "$PKG_DIR/Textures/"

# Not part of the installable package itself -- copied alongside the zip in
# dist/ as release-page assets. README.md used to be maintained by hand here
# and quietly drifted out of sync with the real one (missing the showcase
# video + all 4 tutorial sections added to the root README since) -- always
# copied fresh now, same as CHANGELOG.md/screenshot.png, so it can't drift
# again.
cp "$SRC_README" "$DIST_DIR/README.md"
# The root README's relative links/video embeds (e.g. "docs/showcase.mp4")
# are correct from the REPO ROOT, where README.md itself lives -- GitHub
# resolves relative img/video src paths against the file's own location, so
# copied verbatim into dist/ (one directory down) they'd point at a
# nonexistent dist/docs/... and silently render as broken. Rewriting every
# "docs/" reference to "../docs/" makes them resolve correctly from dist/'s
# actual location instead. screenshot.png is untouched -- it already has its
# own local copy directly in dist/ (below), so its bare relative reference
# is already correct as-is for this file's new location.
# Only the link TARGETS need rewriting -- "(docs/..." for a markdown link
# href, `src="docs/...` for the <video> embed, "](LICENSE)" for the license
# badge -- not the "[docs/..." visible link text (should keep reading as the
# real repo-root-relative path) or the backtick-quoted
# `game_level_architect/LICENSE` prose further down (describes where LICENSE
# lives INSIDE the installed package, true regardless of where this README
# itself is being viewed from -- not a link, and not this file's own root).
sed -i \
    -e 's#(docs/#(../docs/#g' \
    -e 's#src="docs/#src="../docs/#g' \
    -e 's#\](LICENSE)#](../LICENSE)#g' \
    "$DIST_DIR/README.md"
cp "$SRC_CHANGELOG" "$DIST_DIR/CHANGELOG.md"
cp "$SRC_SCREENSHOT" "$DIST_DIR/screenshot.png"

# Sanity checks -- catch a broken source file before it ever reaches a
# tester instead of shipping something that fails to install.
python3 -m py_compile "$PKG_DIR"/*.py
python3 - "$PKG_DIR/__init__.py" <<'PYEOF'
import ast
import sys

path = sys.argv[1]
tree = ast.parse(open(path).read(), filename=path)
top_level_names = {
    node.name for node in tree.body
    if isinstance(node, ast.FunctionDef)
}
assert "register" in top_level_names, "register() not found"
assert "unregister" in top_level_names, "unregister() not found"
assert any(
    isinstance(node, ast.Assign) and any(
        isinstance(t, ast.Name) and t.id == "bl_info" for t in node.targets
    )
    for node in tree.body
), "bl_info not found"
print("register()/unregister()/bl_info: present")
PYEOF

rm -rf "$PKG_DIR/__pycache__"

texture_count=$(find "$PKG_DIR/Textures" -name '*.png' | wc -l | tr -d ' ')
echo "Bundled $texture_count texture(s)"

(cd "$DIST_DIR" && zip -rq "$PKG_NAME.zip" "$PKG_NAME" -x '*__pycache__*' -x '*.pyc')

version=$(python3 -c "
import ast
tree = ast.parse(open('$PKG_DIR/__init__.py').read())
for node in tree.body:
    if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'bl_info' for t in node.targets):
        info = ast.literal_eval(node.value)
        print('.'.join(str(n) for n in info['version']))
        break
")

size=$(du -h "$ZIP_PATH" | cut -f1)
echo ""
echo "Built: $ZIP_PATH ($size)"
echo "Version: $version"

# The Godot addon as a zip of its own, laid out like Godot's asset library wants it: unzip into a project's root and
# addons/gla_import/ is there (with its README and the licence).
GODOT_ZIP="$DIST_DIR/gla_import_godot.zip"
rm -f "$GODOT_ZIP"
GODOT_TMP="$(mktemp -d)"
mkdir -p "$GODOT_TMP/addons"
cp -r "$SCRIPT_DIR/godot/addons/gla_import" "$GODOT_TMP/addons/"
rm -f "$GODOT_TMP"/addons/gla_import/*.uid
cp "$SCRIPT_DIR/godot/README.md" "$GODOT_TMP/addons/gla_import/README.md"
cp "$SRC_LICENSE" "$GODOT_TMP/addons/gla_import/LICENSE"
(cd "$GODOT_TMP" && zip -rq "$GODOT_ZIP" addons)
rm -rf "$GODOT_TMP"
echo "Built: $GODOT_ZIP ($(du -h "$GODOT_ZIP" | cut -f1)), the Godot addon"

# The extension build (Blender 4.2+): the same files plus blender_manifest.toml, at the zip's root, built and checked
# by Blender itself. Kept apart from the ordinary zip: someone with the add-on installed the old way would otherwise
# get it twice. Set BLENDER to a Blender binary; without one the extension zip is skipped.
MANIFEST="$SRC_PKG/blender_manifest.toml"
sed -i -E "s/^version = \"[^\"]*\"/version = \"$version\"/" "$MANIFEST"   # always in step with bl_info
BLENDER_BIN="${BLENDER:-}"
if [ -z "$BLENDER_BIN" ]; then
    for candidate in "$(command -v blender || true)" "$HOME"/Programi/blender-5.2*/blender "$HOME"/Programi/blender-*/blender; do
        [ -n "$candidate" ] && [ -x "$candidate" ] && { BLENDER_BIN="$candidate"; break; }
    done
fi
EXT_ZIP="$DIST_DIR/${PKG_NAME}-${version}-extension.zip"
rm -f "$DIST_DIR/${PKG_NAME}"-*-extension.zip
if [ -n "$BLENDER_BIN" ]; then
    EXT_SRC="$(mktemp -d)"; EXT_OUT="$(mktemp -d)"; EXT_RES="$(mktemp -d)"
    cp -r "$PKG_DIR/." "$EXT_SRC/"
    cp "$MANIFEST" "$EXT_SRC/"
    BLENDER_USER_RESOURCES="$EXT_RES" "$BLENDER_BIN" --command extension validate "$EXT_SRC" >/dev/null
    BLENDER_USER_RESOURCES="$EXT_RES" "$BLENDER_BIN" --command extension build --source-dir "$EXT_SRC" --output-dir "$EXT_OUT" >/dev/null
    mv "$EXT_OUT/${PKG_NAME}-${version}.zip" "$EXT_ZIP"
    rm -rf "$EXT_SRC" "$EXT_OUT" "$EXT_RES"
    echo "Built: $EXT_ZIP ($(du -h "$EXT_ZIP" | cut -f1)), the extension for Blender 4.2+ (not published yet)"
else
    echo "Skipped the extension zip: no Blender found (set BLENDER=/path/to/blender)"
fi
