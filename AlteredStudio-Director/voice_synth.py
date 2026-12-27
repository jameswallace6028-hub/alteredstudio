"""Optional local Kokoro speech worker, isolated from the video runtime."""
import os
from pathlib import Path
import subprocess
import sys
import wave

ROOT = Path(os.environ.get("ALTERED_KOKORO_ROOT",
                           str(Path(__file__).resolve().parent / ".premium" / "kokoro")))
AI_VOICES = {
    "af_heart": "Heart · warm storyteller",
    "af_bella": "Bella · soft and intimate",
    "af_nova": "Nova · brighter and clear",
    "am_michael": "Michael · conversational",
    "am_adam": "Adam · lower, reserved",
    "am_puck": "Puck · energetic",
}


def available():
    return all((ROOT / name).is_file() for name in ("venv/bin/python","model.onnx","voices.bin",".ready"))


def synthesize(line, voice, target):
    if not available():
        raise ValueError("Install the optional local voices with Install_Voices.command, or select a system voice.")
    run = subprocess.run([str(ROOT/"venv/bin/python"), str(Path(__file__).resolve()),
                          str(ROOT), voice, str(line), str(target)],
                         capture_output=True, text=True, timeout=120)
    if run.returncode or not target.is_file():
        raise RuntimeError("The local AI voice could not render. " + run.stderr.strip()[-850:])


if __name__ == "__main__":
    import numpy
    import onnxruntime
    from kokoro_onnx import Kokoro

    folder, name, line, output = sys.argv[1:]
    opts = onnxruntime.SessionOptions()
    opts.intra_op_num_threads = 2
    opts.inter_op_num_threads = 1
    root = Path(folder)
    session = onnxruntime.InferenceSession(str(root/"model.onnx"), opts, providers=["CPUExecutionProvider"])
    model = Kokoro.from_session(session, str(root/"voices.bin"))
    samples, rate = model.create(Path(line).read_text(encoding="utf-8"), voice=name, speed=1.0, lang="en-us")
    pcm = (numpy.clip(samples, -1, 1) * 32767).astype("<i2")
    with wave.open(output, "wb") as handle:
        handle.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        handle.writeframes(pcm.tobytes())
