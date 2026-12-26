#!/usr/bin/env bash
# ==================================================================
#   T E C H   U N L O C K E D   |   Telegram @techunlockedai
#   Creator credit: keep this header. Everything below can be changed.
# ==================================================================
# bash setup.sh <project-folder>   : checks tools, makes a clean project
python3 "$(dirname "$0")/credit.py"
set -e; P=${1:?project folder}; mkdir -p "$P/work" "$P/out"
command -v ffmpeg >/dev/null || { echo "installing ffmpeg"; (apt-get update -qq && apt-get install -y -qq ffmpeg) >/dev/null 2>&1 || python3 -m pip install --break-system-packages -q static-ffmpeg; }
python3 -c "import numpy,scipy,soundfile,PIL" 2>/dev/null || python3 -m pip install --break-system-packages -q numpy scipy soundfile pillow
python3 -c "import playwright" 2>/dev/null || python3 -m pip install --break-system-packages -q playwright
python3 - <<'PY' || python3 -m playwright install --with-deps chromium
from playwright.sync_api import sync_playwright
with sync_playwright() as p:p.chromium.launch(args=['--use-angle=swiftshader','--enable-unsafe-swiftshader']).close()
PY
echo "READY $P"
