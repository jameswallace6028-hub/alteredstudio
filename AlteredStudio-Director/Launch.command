#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
root="$PWD"
base="$root"
if [[ -f .existing-install ]]; then
  IFS= read -r base < .existing-install
elif [[ ! -x "$root/.venv/bin/python" && -x "$root/../AlteredStudio/.venv/bin/python" ]]; then
  base="$root/../AlteredStudio"
fi
if [[ ! -x "$base/.venv/bin/python" ]]; then
  echo "Open Connect_Existing_Install.command or run Setup.command for a fresh installation."
  exit 1
fi
if /usr/bin/curl -fsS --max-time 1 http://127.0.0.1:8192/studio/list >/dev/null 2>&1; then
  open http://127.0.0.1:8192/director
  exit 0
fi
py="$base/.venv/bin/python"
export ALTERED_FFMPEG="$("$py" -c 'import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())')"
export HF_HOME="$root/.runtime/hf"
export PYTORCH_ENABLE_MPS_FALLBACK=1
export ALTERED_COMFY_URL=http://127.0.0.1:8193
export ALTERED_COMFY_IO="$root/.runtime/io"
if [[ -f "$base/.runtime/whisper/.ready" && ! -f "$root/.runtime/whisper/.ready" ]]; then
  export ALTERED_WHISPER_ROOT="$base/.runtime/whisper"
fi
if [[ -x "$root/.captions-venv/bin/python" && -f "$root/.runtime/whisper/.ready" ]]; then
  export ALTERED_WHISPER_PYTHON="$root/.captions-venv/bin/python"
fi
model_pid=
app_pid=
cleanup() {
  [[ -z "$app_pid" ]] || kill "$app_pid" 2>/dev/null || true
  [[ -z "$model_pid" ]] || kill "$model_pid" 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 130' INT TERM
if [[ -f "$base/.runtime/model-ready" && -f "$base/.runtime/comfy/main.py" ]]; then
  mkdir -p "$ALTERED_COMFY_IO"/{input,output,user,temp}
  model_flags=(--lowvram --bf16-unet --bf16-vae)
  if [[ "${1:-}" == "--cpu" ]]; then
    model_flags=(--cpu --fp8_e4m3fn-unet --bf16-vae)
    export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4
  fi
  "$py" "$base/.runtime/comfy/main.py" --listen 127.0.0.1 --port 8193 \
    --input-directory "$ALTERED_COMFY_IO/input" --output-directory "$ALTERED_COMFY_IO/output" \
    --user-directory "$ALTERED_COMFY_IO/user" --temp-directory "$ALTERED_COMFY_IO" \
    --offline --disable-all-custom-nodes --disable-auto-launch --disable-metadata \
    "${model_flags[@]}" --disable-smart-memory --cache-none &
  model_pid=$!
fi
"$py" studio.py &
app_pid=$!
for (( i=0; i<75; i++ )); do
  if /usr/bin/curl -fsS --max-time 1 http://127.0.0.1:8192/studio/list >/dev/null 2>&1; then
    open http://127.0.0.1:8192/director
    break
  fi
  kill -0 "$app_pid" 2>/dev/null || break
  sleep 0.2
done
wait "$app_pid"
