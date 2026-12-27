#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
existing=$(/usr/bin/osascript -e 'POSIX path of (choose folder with prompt "Choose your working AlteredStudio version 1 folder")')
if [[ ! -x "$existing/.venv/bin/python" || ! -f "$existing/.runtime/comfy/main.py" ]]; then
  echo "Select the original folder containing Setup.command and the working AI installation."
  exit 1
fi
printf '%s\n' "$existing" > .existing-install
echo "The existing installation is connected. Open Launch.command in this folder."
