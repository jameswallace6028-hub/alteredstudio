#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PATH="/Library/Frameworks/Python.framework/Versions/3.12/bin:/opt/homebrew/bin:$PATH"
python3 -m venv .detail-venv
.detail-venv/bin/python -m pip install --no-cache-dir 'opencv-contrib-python-headless==4.13.0.92'
part=.detail-venv/FSRCNN_x2.pb.part
trap 'rm -f "$part"' EXIT
curl -fsSL --retry 2 https://raw.githubusercontent.com/Saafke/FSRCNN_Tensorflow/master/models/FSRCNN_x2.pb -o "$part"
printf '%s  %s\n' 366b33f0084c7b3f2bf6724f0a2c77bca94fcec9d7b6d72389d330073b380d5c "$part" | shasum -a 256 -c
mv "$part" .detail-venv/FSRCNN_x2.pb
echo "Detail model installed. Refresh Altered Studio."
