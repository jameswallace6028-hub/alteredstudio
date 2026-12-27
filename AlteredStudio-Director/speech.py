"""Optional offline English speech captions using a project-local Whisper model."""
import os
from pathlib import Path
import sys
import wave

from setup_models import download
import video

MODEL = Path(os.getenv("ALTERED_WHISPER_ROOT", str(Path(__file__).resolve().parent / ".runtime" / "whisper")))
ASSETS = (
    ("config.json", 2317, "14b1b421a90349bc551b881461426b561a874049cb9e4c4864f2ca384f6a7cc5"),
    ("model.bin", 75537502, "1a5afae06a4db91c975c9a9d78be5cc110ee4ea022ad57d55492e4550e936b2a"),
    ("tokenizer.json", 2128466, "929c5252409436dce1b38a75d1abbcb5e132d170d8e324e4e04ed915fa2d22df"),
    ("vocabulary.txt", 422309, "ff77588746d3a2595d32ab5b69ffd7b95ce2441ac57533cb66fc3eb575a115cf"),
)


def install():
    base = ("https://huggingface.co/Systran/faster-whisper-tiny.en/resolve/"
            "0d3d19a32d3338f10357c0889762bd8d64bbdeba")
    for name, size, checksum in ASSETS:
        download(MODEL / name, f"{base}/{name}?download=true", size, checksum)
    (MODEL / ".ready").touch()


def transcribe(audio, target):
    from faster_whisper import WhisperModel
    import numpy as np

    model = WhisperModel(str(MODEL), device="cpu", compute_type="default", cpu_threads=2,
                         local_files_only=True)
    with wave.open(str(audio), "rb") as file:
        if (file.getnchannels(), file.getsampwidth(), file.getframerate()) != (1, 2, 16000):
            raise ValueError("Transcription requires 16 kHz mono PCM audio.")
        samples = np.frombuffer(file.readframes(file.getnframes()), dtype="<i2").astype(np.float32)
    duration = len(samples) / 16000
    segments, _ = model.transcribe(samples / 32768.0, language="en", vad_filter=True,
                                    condition_on_previous_text=False)
    entries = []
    for index, segment in enumerate(segments, 1):
        line = " ".join(segment.text.split())
        if line and segment.start < duration:
            entries.append(f"{index}\n{video.timecode(segment.start)} --> "
                           f"{video.timecode(min(segment.end, duration))}\n{line}\n")
    if entries:
        target.write_text("\n".join(entries), encoding="utf-8")


if __name__ == "__main__":
    if sys.argv[1:] == ["--install"]:
        install()
    else:
        transcribe(Path(sys.argv[1]), Path(sys.argv[2]))
