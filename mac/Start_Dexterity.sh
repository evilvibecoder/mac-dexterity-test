#!/bin/bash
# In Terminal: type  bash  and a space, drag this file into the window, press Return.
source "$(dirname "${BASH_SOURCE[0]}")/_setup.sh"
exec .venv/bin/python dexterity_mac.py
