"""Download and verify pinned third-party model weights."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys

import engine

FILES = [
    ("checkpoints", "Lightricks/LTX-Video", "8984fa25007f376c1a299016d0957a37a2f797bb",
     engine.MODEL, 4461695684, "d6d8fa8ed3a98346787c2503ac80fb5d7cebcf80e356b79a2ba361fbadf97e15"),
    ("text_encoders", "comfyanonymous/flux_text_encoders", "6af2a98e3f615bdfa612fbd85da93d1ed5f69ef5",
     engine.ENCODER, 5157348688, "a498f0485dc9536735258018417c3fd7758dc3bccc0a645feaa472b34955557a"),
]


def matches(path, count, checksum):
    if not path.is_file() or path.stat().st_size != count:
        return False
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest() == checksum


def download(path, url, count, checksum):
    path.parent.mkdir(parents=True, exist_ok=True)
    if matches(path, count, checksum):
        print(f"Verified {path.name}", flush=True)
        return
    partial = path.with_name(path.name + ".part")
    already = partial.stat().st_size if partial.exists() else 0
    if already > count:
        partial.unlink()
        already = 0
    if shutil.disk_usage(path.parent).free < count - already + 4_000_000_000:
        raise RuntimeError("Insufficient free disk space for models and a render reserve.")
    if already < count:
        print(f"Downloading {path.name} ({count/1e6:.1f} MB)", flush=True)
        subprocess.run(["curl", "-fL", "--retry", "3", "--connect-timeout", "30",
                        "--continue-at", "-", "--output", str(partial), url], check=True)
    if not matches(partial, count, checksum):
        if partial.exists() and partial.stat().st_size == count:
            partial.unlink()
        raise RuntimeError(f"Download failed verification for {path.name}. Run setup again to retry.")
    partial.replace(path)


def install(model_root):
    for folder, repository, revision, name, count, checksum in FILES:
        url = f"https://huggingface.co/{repository}/resolve/{revision}/{name}?download=true"
        download(model_root / "models" / folder / name, url, count, checksum)


if __name__ == "__main__":
    install(Path(sys.argv[1]))
