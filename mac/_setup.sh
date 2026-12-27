# Shared by the other scripts: finds Python and installs what Dexterity needs into mac/.venv
# (a folder of its own; nothing else on the Mac is changed).
set -e
cd "$(dirname "${BASH_SOURCE[0]}")"
if [ "$(uname)" != "Darwin" ]; then echo "This only works on a Mac."; exit 1; fi

good() { "$1" -c 'import sys, tkinter; sys.exit(not (sys.version_info >= (3, 11) and tkinter.TkVersion >= 8.6))' >/dev/null 2>&1; }

if [ ! -x .venv/bin/python ] || ! good .venv/bin/python; then
    PY=""
    for v in 3.13 3.12 3.11 3.14 3.15; do
        for p in "/Library/Frameworks/Python.framework/Versions/$v/bin/python$v" "$(command -v python$v || true)"; do
            if [ -z "$PY" ] && [ -n "$p" ] && [ -x "$p" ] && good "$p"; then PY="$p"; fi
        done
    done
    if [ -z "$PY" ]; then
        echo "Python is missing. Install Python 3.13 from https://www.python.org/downloads/macos/"
        echo "(the 'macOS 64-bit universal2 installer'), then run this again."
        exit 1
    fi
    echo "Using $PY"
    rm -rf .venv
    "$PY" -m venv .venv
fi
if ! cmp -s requirements-mac.txt .venv/installed.txt; then
    echo "Installing what Dexterity needs (one time, a few minutes)..."
    .venv/bin/python -m pip install --upgrade pip
    .venv/bin/python -m pip install -r requirements-mac.txt
    cp requirements-mac.txt .venv/installed.txt
fi
