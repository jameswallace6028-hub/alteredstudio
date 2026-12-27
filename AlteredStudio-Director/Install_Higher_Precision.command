#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
py=.premium/video/bin/python
[[ -x "$py" && -f .premium/video.ready ]] || { echo "Install_Quality_Model.command sets up the base model first."; exit 1; }
export HF_HOME="$PWD/.premium/hf"
"$py" install_weights.py quality
echo "Higher Precision is installed. Reopen Altered Studio and select it under Video model."
