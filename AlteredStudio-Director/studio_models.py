"""Optional isolated Apple Silicon tools and the legacy ComfyUI adapter."""
import os
from pathlib import Path
import subprocess
import tempfile
import time

import engine
import video

ROOT = Path(__file__).resolve().parent
RUNTIME = ROOT / ".premium"
MLX = RUNTIME / "video/bin/ltx-2-mlx"
IMAGE = RUNTIME / "image/bin/mflux-generate-z-image-turbo"
MODELS = RUNTIME / "weights"


def run(args, timeout=14400):
    if not video.FFMPEG:
        raise RuntimeError("FFmpeg is unavailable. Connect your working installation first.")
    ffmpeg_dir = str(Path(video.FFMPEG).parent)
    env = dict(os.environ, HF_HUB_OFFLINE="1", HF_HOME=str(RUNTIME / "hf"),
               PYTHONUNBUFFERED="1", PATH=ffmpeg_dir + os.pathsep + os.environ["PATH"])
    env.setdefault("LTX2_GEMMA_MAX_LENGTH", "512")
    env.setdefault("LTX2_VAE_DECODE_BUDGET_GB", "3.5")
    # imageio's bundled FFmpeg has a platform-specific filename. Some CLIs look up ffmpeg by name.
    with tempfile.TemporaryDirectory(dir=RUNTIME) as temp, tempfile.TemporaryFile() as log:
        (Path(temp) / "ffmpeg").symlink_to(Path(video.FFMPEG).resolve())
        env["PATH"] = temp + os.pathsep + env["PATH"]
        process = subprocess.run(list(map(str, args)), env=env, stdout=log,
                                 stderr=subprocess.STDOUT, timeout=timeout, cwd=RUNTIME)
        if process.returncode:
            log.seek(max(0, log.tell()-2500))
            message = log.read().decode(errors="replace").strip()
            if process.returncode in (-9,137) or any(flag in message.lower() for flag in
                    ("out of memory","command buffer","insufficient memory","resource exhausted")):
                raise RuntimeError("The render process ran out of usable memory or was stopped by Metal. "
                                   "Try the standard MLX model with a shorter shot or a lower native resolution.")
            raise RuntimeError(message or f"The local model process exited with code {process.returncode}.")


def release_comfy():
    """Release idle ComfyUI model allocations before launching a separate Metal process."""
    try:
        engine.request("/free", b'{"unload_models":true,"free_memory":true}',
                       {"Content-Type":"application/json"}, raw=True)
    except RuntimeError:
        return
    time.sleep(1)


def render(prompt, settings, work, reference, target, report, *, speech=None, end_reference=None):
    width, height, frames = settings["width"], settings["height"], settings["frames"]
    fps = settings["fps"]
    if settings["model"] in ("mlx", "mlx_q8"):
        if not (RUNTIME / "video.ready").is_file():
            raise ValueError("Run Install_Quality_Model.command to install the optional MLX model.")
        q8 = settings["model"] == "mlx_q8"
        if q8 and not (RUNTIME / "quality.ready").is_file():
            raise ValueError("Run Install_Higher_Precision.command to add the Q8 model.")
        mode = ["a2v", "--audio", speech] if speech else ["generate", "--no-audio"]
        args = [MLX, *mode, "--distilled", "--low-ram",
                "--model", MODELS / ("ltx-q8" if q8 else "ltx"), "--gemma", MODELS / "gemma",
                "--width", width, "--height", height, "--frames", frames,
                "--frame-rate", fps, "--seed", settings["seed"], "--prompt", prompt,
                "--output", target]
        crf = [0] if settings.get("clean_reference") else []
        if reference:
            args += ["--image", reference, 0, settings["strength"], "replace", *crf]
        if end_reference:
            args += ["--image", end_reference, frames - 1, 0.75, "guide", *crf]
        if settings["negative"] and not speech:
            args += ["--nag", "--negative-prompt", settings["negative"]]
        report("Rendering speech-driven mouth motion with LTX 2.3 MLX." if speech else
               "Rendering with LTX 2.3 MLX. The low-memory mode streams weights from disk.")
        release_comfy()
        run(args)
        if not target.is_file() or not target.stat().st_size:
            raise RuntimeError("MLX did not produce a video.")
        return
    pattern = engine.render(prompt, settings["seed"], (width, height, frames), work,
                            reference, report, fps=fps, strength=settings["strength"],
                            steps=settings["steps"], negative_prompt=settings["negative"],
                            cfg=1.5 if settings["negative"] else 1.0)
    video.ffmpeg("-framerate", fps, "-i", pattern, "-an", "-c:v", "libx264",
                 "-threads", 2, "-crf", 16, "-pix_fmt", "yuv420p", "-movflags", "+faststart", target)


def image(prompt, seed, target):
    if not (RUNTIME / "image.ready").is_file():
        raise ValueError("Run Install_Still_Model.command to enable Z-Image reference stills.")
    release_comfy()
    run([IMAGE, "--model", MODELS / "zimage", "--base-model", "z-image-turbo",
         "--low-ram", "--steps", 9, "--seed", seed, "--width", 576, "--height", 1024,
         "--prompt", prompt, "--output", target])
    if not target.is_file() or not target.stat().st_size:
        raise RuntimeError("FLUX did not produce an image.")
