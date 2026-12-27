"""Materialize pinned, filtered local model snapshots in the premium runtime."""
from fnmatch import fnmatch
from pathlib import Path
import shutil
import sys

from huggingface_hub import HfApi, snapshot_download

ROOT = Path(__file__).resolve().parent
RUNTIME = ROOT / ".premium"
COMMON = ["*.json", "*.model", "LICENSE", "README.md"]
SPECS = {
    "video": [
        ("ltx", "dgrauet/ltx-2.3-mlx-q4", "f306259444116d71927188af2fbbf7fdc1a8089a",
         COMMON + ["transformer-distilled-1.1.safetensors", "connector.safetensors",
                   "vae_encoder.safetensors", "vae_decoder.safetensors",
                   "spatial_upscaler_x2_v1_1.safetensors", "audio_vae.safetensors", "vocoder.safetensors"]),
        ("gemma", "mlx-community/gemma-3-12b-it-4bit", "86cc6a8dedbc456dd0e4af01a9d09f396f77e558",
         COMMON + ["*.safetensors"]),
    ],
    "image": [
        ("zimage", "mflux-community/z-image-turbo-mflux-q4", "f427e257d8e6ffa03edd4d9ac554a05809da456c",
         COMMON + ["*.safetensors", "*.txt"]),
    ],
}


def install_quality():
    repo = "dgrauet/ltx-2.3-mlx-q8"
    revision = "69f8f11996b7b2ee54e82d0db7a5acad14b8685d"
    model = "transformer-distilled-1.1.safetensors"
    base = RUNTIME / "weights" / "ltx"
    dest = RUNTIME / "weights" / "ltx-q8"
    if not (RUNTIME / "video.ready").is_file():
        raise RuntimeError("Install the standard LTX 2.3 MLX model first.")
    shared = [f for f in SPECS["video"][0][3] if f.endswith(".safetensors") and f != model]
    if any(not (base / name).is_file() for name in shared):
        raise RuntimeError("The standard model is missing a shared component. Reinstall it first.")
    remaining = 20_597_189_549 - ((dest/model).stat().st_size if (dest/model).is_file() else 0)
    used = sum(x.stat().st_size for x in ROOT.rglob("*") if x.is_file() and not x.is_symlink())
    if used + remaining > 93_000_000_000 or shutil.disk_usage(ROOT).free < remaining + 5_000_000_000:
        raise RuntimeError("The optional Q8 model needs about 21 GB plus free space for renders.")
    snapshot_download(repo, revision=revision, allow_patterns=COMMON+[model], local_dir=dest, max_workers=2)
    if (dest / model).stat().st_size != 20_597_189_549:
        raise RuntimeError("Unexpected Q8 model size. Installation was not marked ready.")
    for name in shared:
        link = dest / name
        if not link.exists() and not link.is_symlink():
            link.symlink_to(Path("../ltx") / name)
        if not link.is_file():
            raise RuntimeError(f"Unable to share {name} with the standard model.")
    (RUNTIME / "quality.ready").touch()


def install(kind):
    api = HfApi()
    remaining = 0
    for name, repo, revision, patterns in SPECS[kind]:
        dest = RUNTIME / "weights" / name
        for item in api.model_info(repo, revision=revision, files_metadata=True).siblings:
            path = dest / item.rfilename
            if any(fnmatch(item.rfilename, pattern) for pattern in patterns) and (
                    not path.is_file() or path.stat().st_size != item.size):
                remaining += item.size or 0
    used = sum(x.stat().st_size for x in ROOT.rglob("*") if x.is_file() and not x.is_symlink())
    if used + remaining > 93_000_000_000 or shutil.disk_usage(ROOT).free < remaining + 5_000_000_000:
        raise RuntimeError("Free project storage before downloading these weights.")
    for name, repo, revision, patterns in SPECS[kind]:
        snapshot_download(repo, revision=revision, allow_patterns=patterns,
                          local_dir=RUNTIME / "weights" / name, max_workers=2)
    (RUNTIME / (kind + ".ready")).touch()


if __name__ == "__main__":
    if sys.argv[1] == "quality":
        install_quality()
    else:
        install(sys.argv[1])
