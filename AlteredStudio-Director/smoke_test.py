"""Render a real short test clip through the running local model server."""
import argparse
from pathlib import Path
import tempfile
import time

import engine
import video


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", type=Path, help="Optional image to condition the shot")
    parser.add_argument("--output", type=Path, default=Path("model-test.mp4"))
    parser.add_argument("--tiny", action="store_true", help="Use 96×160 and only nine frames")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new output filename.")
    dimensions = (96, 160, 9) if args.tiny else engine.PROFILES["quick"]
    prompt = ("A small glossy red strawberry rolls slowly from left to right across a polished "
              "dark slate tabletop, warm studio lighting, close-up locked-off camera.")
    start = time.monotonic()
    with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as scratch:
        pattern = engine.render(prompt, 42, dimensions, Path(scratch), args.image,
                                lambda message: print(message, flush=True))
        video.ffmpeg("-framerate", engine.FPS, "-i", pattern, "-an", "-c:v", "libx264",
                     "-pix_fmt", "yuv420p", "-movflags", "+faststart", args.output)
    print(f"Generated {dimensions[2]} frames at {dimensions[0]}×{dimensions[1]} "
          f"in {time.monotonic()-start:.1f}s. Saved {args.output}", flush=True)


if __name__ == "__main__":
    main()
