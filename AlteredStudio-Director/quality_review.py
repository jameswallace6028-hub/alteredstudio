"""Measure late-shot edge contrast without loading another model."""
import statistics
import subprocess

import video


def edge_energy(frame, width, height):
    total = 0
    for y in range(1, height - 1):
        for x in range(1, width - 1):
            i = y * width + x
            total += abs(4 * frame[i] - frame[i-1] - frame[i+1] -
                         frame[i-width] - frame[i+width])
    return total / ((width - 2) * (height - 2))


def measure(path):
    width, height = 120, 200
    try:
        raw = subprocess.check_output(
            [video.FFMPEG, "-v", "error", "-i", str(path), "-map", "0:v:0",
             "-vf", f"fps=2,scale={width}:{height}:flags=area,format=gray",
             "-c:v", "rawvideo", "-threads", "1", "-f", "rawvideo", "pipe:1"],
            stderr=subprocess.DEVNULL, timeout=15)
    except (OSError, subprocess.SubprocessError):
        return None
    area = width * height
    count = len(raw) // area
    if count < 4:
        return None
    values = [edge_energy(raw[i*area:(i+1)*area], width, height) for i in range(count)]
    edge = max(1, count//3)
    initial = statistics.median(values[:edge])
    final = statistics.median(values[-edge:])
    if initial < 1.0:
        return None
    return {"edge_ratio":round(final/initial,2)}
