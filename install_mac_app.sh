#!/bin/bash
# Copy KaraokeGUI.app to /Applications and point it at this repo (repo_path.txt).

set -euo pipefail
REPO="$(cd "$(dirname "$0")" && pwd)"
SRC="$REPO/KaraokeGUI.app"
DEST="/Applications/KaraokeGUI.app"

if [[ ! -d "$SRC" ]]; then
	echo "Missing $SRC" >&2
	exit 1
fi

echo "Installing to $DEST ..."
rm -rf "$DEST"
cp -R "$SRC" "$DEST"
mkdir -p "$DEST/Contents/Resources"
printf '%s\n' "$REPO" >"$DEST/Contents/Resources/repo_path.txt"
chmod +x "$DEST/Contents/MacOS/KaraokeGUI"
xattr -cr "$DEST" 2>/dev/null || true

if [[ -x "$REPO/.venv/bin/pip" ]]; then
	echo "Installing PySide6 into $REPO/.venv ..."
	"$REPO/.venv/bin/pip" install -q -r "$REPO/requirements.txt" || true
fi

echo "Done. repo_path.txt -> $REPO"
echo "Open from Applications or: open -a KaraokeGUI"
