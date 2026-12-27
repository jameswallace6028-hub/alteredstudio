"""Streaming two-times neural super-resolution for finished clips."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
PYTHON = ROOT / ".detail-venv/bin/python"
WEIGHTS = ROOT / ".detail-venv/FSRCNN_x2.pb"


def available():
    return PYTHON.is_file() and WEIGHTS.is_file()


def enhance(source, target, ffmpeg):
    if not available():
        raise ValueError("Open Install_Detail_Model.command first.")
    result = subprocess.run([str(PYTHON), __file__, str(source), str(target), ffmpeg],
                            capture_output=True, text=True, timeout=3600)
    if result.returncode:
        raise RuntimeError("Detail pass failed. " + result.stderr[-1500:])


def encode(source, target, ffmpeg):
    import cv2

    cv2.setNumThreads(2)
    model = cv2.dnn_superres.DnnSuperResImpl_create()
    model.readModel(str(WEIGHTS))
    model.setModel("fsrcnn", 2)
    capture = cv2.VideoCapture(source)
    try:
        ok, frame = capture.read()
        fps = capture.get(cv2.CAP_PROP_FPS)
        if not ok or fps <= 0:
            raise RuntimeError("Could not decode the clip or determine its frame rate.")
        height, width = frame.shape[:2]
        args = [ffmpeg, "-nostdin", "-y", "-v", "error", "-f", "rawvideo", "-pixel_format",
                "bgr24", "-video_size", f"{width*2}x{height*2}", "-framerate", str(fps),
                "-i", "pipe:0", "-an", "-c:v", "libx264", "-threads", "2", "-preset",
                "veryfast", "-crf", "15", "-pix_fmt", "yuv420p", target]
        with subprocess.Popen(args, stdin=subprocess.PIPE) as encoder:
            try:
                while ok:
                    encoder.stdin.write(model.upsample(frame).tobytes())
                    ok, frame = capture.read()
            finally:
                encoder.stdin.close()
            if encoder.wait():
                raise RuntimeError("FFmpeg could not encode the enhanced clip.")
    finally:
        capture.release()


if __name__ == "__main__":
    encode(*sys.argv[1:])
