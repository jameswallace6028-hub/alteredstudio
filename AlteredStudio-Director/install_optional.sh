#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
[[ "$(uname -s)" == Darwin && "$(uname -m)" == arm64 ]] || { echo "This model requires Apple Silicon."; exit 1; }
export PATH="/Library/Frameworks/Python.framework/Versions/3.12/bin:/opt/homebrew/bin:$PATH"
export HF_HOME="$PWD/.premium/hf" PIP_NO_CACHE_DIR=1
kind="$1"
python3 -m venv ".premium/$kind"
py=".premium/$kind/bin/python"
case "$kind" in
  video)
    echo "LTX 2.3 and its text encoder download about 28.5 GB. See START_HERE.md for licenses."
    checkout=".premium/ltx-source"
    pin=6a25c29131bb5a99720f1d3a668b5bd435188a00
    mkdir -p "$checkout"
    [[ -d "$checkout/.git" ]] || git -C "$checkout" init -q
    if [[ "$(git -C "$checkout" rev-parse HEAD 2>/dev/null || true)" != "$pin" ]]; then
      git -C "$checkout" fetch --depth=1 https://github.com/dgrauet/ltx-2-mlx "$pin"
      git -C "$checkout" checkout --detach FETCH_HEAD
    fi
    "$py" -m pip install "$checkout/packages/ltx-core-mlx" "$checkout/packages/ltx-pipelines-mlx"
    .premium/video/bin/ltx-2-mlx generate --help >/dev/null
    ;;
  image)
    echo "Z-Image Turbo Q4 downloads about 6 GB."
    "$py" -m pip install 'mflux @ git+https://github.com/filipstrand/mflux.git@004bbae6493de13f41c9863d30f2296d2c1cd34e'
    .premium/image/bin/mflux-generate-z-image-turbo --help >/dev/null
    ;;
  *) exit 2 ;;
esac
"$py" install_weights.py "$kind"
echo "Installed. Refresh Altered Studio in your browser."
