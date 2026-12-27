#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PATH="/Library/Frameworks/Python.framework/Versions/3.12/bin:/opt/homebrew/bin:$PATH"
export PIP_NO_CACHE_DIR=1
root="$PWD/.premium/kokoro"
mkdir -p "$root"
printf '%s\n' 'Installing six offline Kokoro voices. Model downloads total about 121 MB.'
if [[ ! -x "$root/venv/bin/python" ]]; then python3 -m venv "$root/venv"; fi
"$root/venv/bin/python" -m pip install 'kokoro-onnx==0.4.9'
url=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
fetch() {
  local upstream="$1" local_name="$2" sha="$3"
  if [[ -f "$root/$local_name" ]] && printf '%s  %s\n' "$sha" "$root/$local_name" | shasum -a 256 -c - >/dev/null; then
    return
  fi
  curl --fail --location --retry 2 --connect-timeout 15 "$url/$upstream" -o "$root/$local_name.part"
  printf '%s  %s\n' "$sha" "$root/$local_name.part" | shasum -a 256 -c -
  mv -f "$root/$local_name.part" "$root/$local_name"
}
fetch kokoro-v1.0.int8.onnx model.onnx 6e742170d309016e5891a994e1ce1559c702a2ccd0075e67ef7157974f6406cb
fetch voices-v1.0.bin voices.bin bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d
testdir="$(mktemp -d)"
trap 'rm -rf "$testdir"' EXIT
printf '%s\n' 'You kept the spare key?' >"$testdir/smoke.txt"
"$root/venv/bin/python" voice_synth.py "$root" af_heart "$testdir/smoke.txt" "$testdir/smoke.wav"
[[ -s "$testdir/smoke.wav" ]]
touch "$root/.ready"
echo 'Voices installed. Refresh the Director page to select one.'
