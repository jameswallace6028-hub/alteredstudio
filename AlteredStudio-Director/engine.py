"""Local ComfyUI adapter. Replace this module's engine with another render adapter as needed."""
import json
import mimetypes
import os
import re
from pathlib import Path
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from uuid import uuid4

URL = os.getenv("ALTERED_COMFY_URL", "http://127.0.0.1:8191")
MODEL = "ltxv-2b-0.9.8-distilled-fp8.safetensors"
ENCODER = "t5xxl_fp8_e4m3fn_scaled.safetensors"
FPS = 24
PROFILES = {"quick": (192, 320, 25), "standard": (288, 512, 49), "detail": (384, 672, 73)}


def request(path, data=None, headers=None, raw=False):
    target = Request(URL + path, data=data, headers=headers or {})
    try:
        with urlopen(target, timeout=30) as response:
            return response.read() if raw else json.load(response)
    except HTTPError as exc:
        raise RuntimeError(f"Model server rejected the request ({exc.code}): "
                           + exc.read(2500).decode(errors="replace")) from exc
    except (URLError, TimeoutError) as exc:
        raise RuntimeError("Model server is unreachable. Open Launch.command with the model installed.") from exc


def workflow(prompt, seed, dimensions, image=None, *, fps=24, strength=0.9, steps=8, negative_prompt="", cfg=1.0):
    width, height, length = dimensions
    graph = {}

    def add(key, kind, **inputs):
        graph[key] = {"class_type": kind, "inputs": inputs}
        return [key, 0]

    model = add("1", "CheckpointLoaderSimple", ckpt_name=MODEL)
    encoder = add("2", "CLIPLoader", clip_name=ENCODER, type="ltxv", device="cpu")
    positive = add("3", "CLIPTextEncode", text=prompt, clip=encoder)
    negative = add("4", "CLIPTextEncode", text=negative_prompt, clip=encoder)
    vae = ["1", 2]
    size = dict(width=width, height=height, length=length, batch_size=1)
    if image:
        source = add("5", "LoadImage", image=image)
        add("6", "LTXVImgToVideo", positive=positive, negative=negative, image=source,
            vae=vae, strength=strength, **size)
        positive, negative, latent = ["6", 0], ["6", 1], ["6", 2]
    else:
        latent = add("6", "EmptyLTXVLatentVideo", **size)
    add("7", "LTXVConditioning", positive=positive, negative=negative, frame_rate=float(fps))
    # The checkpoint metadata specifies these eight denoising timesteps.
    schedule = ("1", "0.9937", "0.9875", "0.9812", "0.975", "0.9094", "0.725", "0.4219")
    selected = [schedule[round(i * 7 / (steps - 1))] for i in range(steps)]
    sigmas = add("8", "ManualSigmas", sigmas=",".join([*selected, "0"]))
    sampler = add("9", "KSamplerSelect", sampler_name="euler")
    samples = add("10", "SamplerCustom", model=model, add_noise=True, noise_seed=seed,
                  cfg=cfg, positive=["7", 0], negative=["7", 1], sampler=sampler,
                  sigmas=sigmas, latent_image=latent)
    frames = add("11", "VAEDecodeTiled", samples=samples, vae=vae, tile_size=256,
                 overlap=64, temporal_size=16, temporal_overlap=4)
    add("12", "PreviewImage", images=frames)
    return graph


def upload_image(path):
    boundary = uuid4().hex
    name = boundary + path.suffix
    kind = mimetypes.guess_type(name)[0] or "application/octet-stream"
    prefix = (f'--{boundary}\r\nContent-Disposition: form-data; name="image"; filename="{name}"'
              f'\r\nContent-Type: {kind}\r\n\r\n')
    return request("/upload/image", prefix.encode() + path.read_bytes() +
                   f"\r\n--{boundary}--\r\n".encode(),
                   {"Content-Type": f"multipart/form-data; boundary={boundary}"})["name"]


def render(prompt, seed, dimensions, directory, image=None, report=lambda _: None, **options):
    directory.mkdir(parents=True, exist_ok=True)
    uploaded = upload_image(image) if image else None
    headers = {"Content-Type": "application/json"}
    model_root = os.getenv("ALTERED_COMFY_IO") or os.getenv("ALTERED_MODEL_ROOT")
    previews = []
    try:
        job = request("/prompt", json.dumps({"prompt": workflow(prompt, seed, dimensions, uploaded, **options)}).encode(),
                      headers)["prompt_id"]
        report("Model is generating frames. First runs load the weights.")
        deadline = time.monotonic() + 4 * 3600
        while time.monotonic() < deadline:
            history = request("/history/" + job).get(job)
            if history:
                result = history.get("outputs", {}).get("12", {}).get("images", [])
                if not result:
                    raise RuntimeError("Model rendering failed. See the launcher window for details. "
                                       + str(history.get("status", {}))[-1200:])
                previews = result
                if len(result) != dimensions[2]:
                    raise RuntimeError(f"Model returned {len(result)} frames. Expected {dimensions[2]}.")
                for index, item in enumerate(result):
                    query = urlencode({k: item[k] for k in ("filename", "subfolder", "type")})
                    (directory / f"frame_{index:05}.png").write_bytes(request("/view?" + query, raw=True))
                return directory / "frame_%05d.png"
            time.sleep(2)
        request("/interrupt", b"{}", headers)
        raise RuntimeError("The model exceeded the four-hour per-scene timeout and was interrupted.")
    finally:
        if model_root:
            if uploaded:
                (Path(model_root) / "input" / Path(uploaded).name).unlink(missing_ok=True)
            for item in previews:
                name = item["filename"]
                if (item["type"] == "temp" and not item["subfolder"] and
                        re.fullmatch(r"ComfyUI_temp_[a-z]{5}_[0-9]+_\.png", name)):
                    (Path(model_root) / "temp" / name).unlink(missing_ok=True)
