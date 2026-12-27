#!/bin/bash
# Makes mac/dist/Dexterity.app. Has to run on a Mac.
source "$(dirname "${BASH_SOURCE[0]}")/_setup.sh"
.venv/bin/python -m pip install pyinstaller
rm -rf build dist
.venv/bin/python -m PyInstaller --noconfirm --clean DexterityMac.spec
echo
echo "Done: $(pwd)/dist/Dexterity.app"
echo "macOS treats every new build as a new program: allow Screen Recording and Accessibility again."
