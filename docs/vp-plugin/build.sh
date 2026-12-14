#!/usr/bin/env bash
# Builds the Visual Paradigm plugin. "./build.sh install" also copies it into VP's plugin folder.
set -euo pipefail
cd "$(dirname "$0")"
VP="${VP_APP:-/Applications/Visual Paradigm.app}/Contents/Resources"
OUT=build/soldata.classdiagram
rm -rf build && mkdir -p "$OUT/classes"
# VP's trimmed JDK cannot read jars, so unpack the API classes first
unzip -qo "$VP/app/lib/openapi.jar" -d build/api
"$VP/jre.bundle/Contents/Home/bin/javac" -encoding UTF-8 -cp build/api -d "$OUT/classes" src/SoldataPlugin.java
cp plugin.xml ../solset_class_diagram.xmi "$OUT/"
echo "built $PWD/$OUT"
if [ "${1:-}" = "install" ]; then
    DEST="$HOME/Library/Application Support/VisualParadigm/plugins"
    mkdir -p "$DEST" && rm -rf "$DEST/soldata.classdiagram" && cp -R "$OUT" "$DEST/"
    echo "installed to $DEST/soldata.classdiagram - restart Visual Paradigm"
fi
