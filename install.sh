#!/usr/bin/env bash
# YT Karaoke — one-shot installer for macOS (ARM and Intel)
# Usage: bash install.sh
#        curl -fsSL https://raw.githubusercontent.com/BlaineCowen/karaokify/master/install.sh | bash

set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd || pwd)"
APP_NAME="KaraokeGUI"
APP_SRC="$REPO/KaraokeGUI.app"
APP_DEST="/Applications/KaraokeGUI.app"

# Venv lives in Application Support so /Applications can always read it,
# regardless of where the repo is (Documents, Desktop, Downloads, etc.)
APP_SUPPORT="$HOME/Library/Application Support/KaraokeGUI"
VENV="$APP_SUPPORT/.venv"

# ── helpers ───────────────────────────────────────────────────────────────────

info()    { printf '\033[1;34m==> \033[0m%s\n' "$*"; }
success() { printf '\033[1;32m✓   \033[0m%s\n' "$*"; }
warn()    { printf '\033[1;33m⚠   \033[0m%s\n' "$*"; }
die()     { printf '\033[1;31mERROR: \033[0m%s\n' "$*" >&2; exit 1; }

# ── 1. Homebrew ───────────────────────────────────────────────────────────────

if ! command -v brew &>/dev/null; then
    info "Homebrew not found — installing..."
    /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
    if [[ -x /opt/homebrew/bin/brew ]]; then
        eval "$(/opt/homebrew/bin/brew shellenv)"
    elif [[ -x /usr/local/bin/brew ]]; then
        eval "$(/usr/local/bin/brew shellenv)"
    fi
fi
success "Homebrew: $(brew --version | head -1)"

# ── 2. ffmpeg ─────────────────────────────────────────────────────────────────

if ! command -v ffmpeg &>/dev/null; then
    info "Installing ffmpeg..."
    brew install ffmpeg
fi
success "ffmpeg: $(ffmpeg -version 2>&1 | head -1)"

# ── 3. Python 3.11+ ───────────────────────────────────────────────────────────

PY=""
for candidate in python3.13 python3.12 python3.11; do
    if command -v "$candidate" &>/dev/null; then
        PY="$(command -v "$candidate")"
        break
    fi
done

if [[ -z "$PY" ]] && command -v python3 &>/dev/null; then
    if python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3,11) else 1)' 2>/dev/null; then
        PY="$(command -v python3)"
    fi
fi

if [[ -z "$PY" ]]; then
    warn "Python 3.11+ not found. Installing via Homebrew..."
    brew install python@3.11
    PY="$(brew --prefix python@3.11)/bin/python3.11"
fi

[[ -x "$PY" ]] || die "Python executable not found at $PY"
success "Python: $($PY --version)"

# ── 4. Virtual environment in Application Support ────────────────────────────
# Stored here so /Applications/KaraokeGUI.app can always read it —
# macOS sandboxing blocks apps from accessing ~/Documents, ~/Desktop, etc.

mkdir -p "$APP_SUPPORT"
if [[ ! -d "$VENV" ]]; then
    info "Creating venv in Application Support..."
    "$PY" -m venv "$VENV"
else
    info "Refreshing venv in Application Support..."
fi
success "venv: $VENV"

# ── 5. Install all Python dependencies ───────────────────────────────────────

info "Installing Python packages (PySide6, yt-dlp, demucs)..."
info "This may take several minutes on first run."
"$VENV/bin/pip" install --quiet --upgrade pip setuptools
"$VENV/bin/pip" install --quiet "PySide6>=6.6.0" "yt-dlp>=2024.1.0" demucs
success "Python packages installed"

# ── 6. Install KaraokeGUI.app to /Applications ───────────────────────────────

if [[ ! -d "$APP_SRC" ]]; then
    die "KaraokeGUI.app not found at $APP_SRC. Make sure you cloned the full repo."
fi

info "Installing $APP_NAME to $APP_DEST..."
rm -rf "$APP_DEST"
cp -R "$APP_SRC" "$APP_DEST"
mkdir -p "$APP_DEST/Contents/Resources"
printf '%s\n' "$REPO" >"$APP_DEST/Contents/Resources/repo_path.txt"
chmod +x "$APP_DEST/Contents/MacOS/$APP_NAME"
xattr -cr "$APP_DEST" 2>/dev/null || true
success "App installed to $APP_DEST"

# ── Done ──────────────────────────────────────────────────────────────────────

echo ""
echo "────────────────────────────────────────────────────────"
success "YT Karaoke installed!"
echo ""
echo "  Open from Applications, or run:"
echo "    open -a KaraokeGUI"
echo ""
echo "  Note: Demucs will download its AI model (~830 MB) on first use."
echo ""
echo "  To run tests:"
echo "    $VENV/bin/pytest $REPO/tests/ -v"
echo "────────────────────────────────────────────────────────"
