#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_CACHE_DIR=1
if [[ "$(uname -s)" != Darwin || "$(uname -m)" != arm64 ]]; then
  echo "This setup launcher is for Apple Silicon macOS. See START_HERE.md."
  exit 1
fi
export PATH="/Library/Frameworks/Python.framework/Versions/3.12/bin:/opt/homebrew/bin:$PATH"
if ! python3 -c 'import sys; assert (3, 11) <= sys.version_info[:2] <= (3, 13)' 2>/dev/null; then
  echo "Install the free macOS universal2 Python 3.12 from python.org, then reopen Setup.command."
  exit 1
fi
python3 -m venv .venv
.venv/bin/python -m pip install 'imageio-ffmpeg==0.6.0'
echo "The editor is ready. You can launch it even if you skip the model installation."
if [[ "${1:-}" != "--models" ]]; then
  read -r -p "Install the free local AI engine and about 9.6 GB of model weights? [y/N] " choice
  [[ "$choice" == [yY] ]] || exit 0
fi
.venv/bin/python -c 'import shutil; from pathlib import Path; p=Path("."); s=sum(x.stat().st_size for x in p.rglob("*") if x.is_file() and not x.is_symlink()); assert s < 80_000_000_000 and shutil.disk_usage(p).free > 16_000_000_000, "Need 16 GB free and a project under 80 GB for model setup."'
if ! git --version >/dev/null 2>&1; then
  echo "macOS needs its free Command Line Tools for git. Run xcode-select --install, finish the Apple prompt, then reopen Setup.command."
  exit 1
fi
commit=2d06125c9fa2706ce468ec85c30485fec8b9a691
mkdir -p .runtime/comfy
if [[ ! -d .runtime/comfy/.git ]]; then
  git -C .runtime/comfy init -q
fi
if [[ "$(git -C .runtime/comfy rev-parse HEAD 2>/dev/null || true)" != "$commit" ]]; then
  git -C .runtime/comfy fetch --depth=1 https://github.com/Comfy-Org/ComfyUI.git "$commit"
  git -C .runtime/comfy checkout --detach FETCH_HEAD
fi
export HF_HOME="$PWD/.runtime/hf"
mkdir -p .runtime/tmp
export TMPDIR="$PWD/.runtime/tmp"
.venv/bin/python -m pip install -r .runtime/comfy/requirements.txt
.venv/bin/python setup_models.py .runtime/comfy
touch .runtime/model-ready
echo "Setup finished. Open Launch.command to start Altered Studio."
