#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PATH="/Library/Frameworks/Python.framework/Versions/3.12/bin:/opt/homebrew/bin:$PATH"
python3 -m venv .captions-venv
.captions-venv/bin/python -m pip install --no-cache-dir 'faster-whisper==1.2.1'
.captions-venv/bin/python speech.py --install
echo "Offline captions installed. Restart the launcher."
