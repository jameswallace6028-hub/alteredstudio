"""FFmpeg composition and social video exports."""
from array import array
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys

FFMPEG = os.environ.get("ALTERED_FFMPEG") or shutil.which("ffmpeg")


def ffmpeg(*args, cwd=None):
    if not FFMPEG:
        raise RuntimeError("FFmpeg is missing. Open Setup.command first.")
    process = subprocess.run([FFMPEG, "-nostdin", "-hide_banner", "-loglevel", "error",
                              "-filter_threads", "2", "-filter_complex_threads", "2", "-y",
                              *map(str, args)], capture_output=True, text=True, cwd=cwd)
    if process.returncode:
        raise RuntimeError("FFmpeg could not render this media. " + process.stderr[-1800:])


def frame_count(path):
    """Count decoded frames in a short proxy using the bundled FFmpeg."""
    result = subprocess.run(
        [FFMPEG, "-nostdin", "-v", "error", "-threads", "2", "-i", str(path),
         "-map", "0:v:0", "-an", "-progress", "pipe:1", "-f", "null", "-"],
        capture_output=True, text=True, check=True, timeout=60,
    )
    frames = [int(line.split("=",1)[1]) for line in result.stdout.splitlines() if line.startswith("frame=")]
    return frames[-1] if frames else 0


def scene(source, destination, seconds, size, kind):
    width, height = size
    crop = (f"scale={width}:{height}:force_original_aspect_ratio=increase:"
            f"force_divisible_by=2:flags=lanczos,crop={width}:{height},setsar=1")
    if kind == "frames":
        input_args = ["-framerate", "24"]
        filters = crop + ",fps=24,tpad=stop_mode=clone:stop_duration=70"
    elif kind == "image":
        input_args = []
        filters = (crop + f",scale={width * 2}:{height * 2},"
                   f"zoompan=z='min(zoom+0.0008,1.18)':x='iw/2-iw/zoom/2':"
                   f"y='ih/2-ih/zoom/2':d={round(seconds * 24)}:s={width}x{height}:fps=24")
    else:
        input_args = ["-stream_loop", "-1"]
        filters = crop + ",fps=24"
    ffmpeg(*input_args, "-i", source, "-vf", filters, "-frames:v", round(seconds * 24),
           "-an", "-c:v", "libx264", "-threads", "2", "-preset", "veryfast",
           "-crf", "19", "-pix_fmt", "yuv420p", destination)


def music_direction(music, lengths):
    """Map relative RMS energy to camera and motion directions for each shot."""
    process = subprocess.run([FFMPEG, "-nostdin", "-loglevel", "error",
                              "-stream_loop", "-1", "-i", str(music), "-vn",
                              "-t", str(round(sum(lengths), 6)), "-ac", "1", "-ar", "4000",
                              "-f", "s16le", "-"], capture_output=True)
    if process.returncode:
        raise ValueError("The music track could not be decoded.")
    samples = array("h", process.stdout)
    if sys.byteorder != "little":
        samples.byteswap()
    strengths = []
    at = 0
    for seconds in lengths:
        end = at + round(seconds * 4000)
        window = samples[at:end]
        strengths.append(math.sqrt(sum(x*x for x in window) / max(1, len(window))))
        at = end
    median = sorted(strengths)[len(strengths) // 2]
    return [
        "Energetic subject motion and decisive camera movement." if median and x > median * 1.14
        else "Restrained subject movement and a steady camera." if median and x < median * 0.8
        else "Steady, rhythmic motion with a smooth camera move."
        for x in strengths
    ]


def split_runtime(duration, count):
    # Allocate whole frames so scene rounding cannot change the total duration.
    return [(duration * 24 * (i + 1) // count - duration * 24 * i // count) / 24
            for i in range(count)]


def timecode(seconds):
    milliseconds = round(seconds * 1000)
    seconds, milliseconds = divmod(milliseconds, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02},{milliseconds:03}"


def compose(work, output, lengths, music=None, sound=False, dialogue=None, music_gain=None):
    listing = work / "list.txt"
    listing.write_text("".join(f"file 'scene-{i}.mp4'\n" for i in range(len(lengths))))
    args = ["-f", "concat", "-safe", "1", "-i", listing]
    duration = round(sum(lengths), 6)
    if music:
        args += ["-stream_loop", "-1", "-i", music]
    if sound:
        notes = []
        start = 0.0
        for seconds in lengths:
            offset = f"t-{start:.6f}"
            end = start + 0.12
            notes.append(f"if(between(t,{start:.6f},{end:.6f}),"
                         f"0.16*sin(2*PI*440*({offset}))*exp(-35*({offset})),0)")
            start += seconds
        source = "+".join(notes)
        args += ["-f", "lavfi", "-i", f"aevalsrc='{source}':s=48000:d={duration}"]
    gains = ([music_gain if music_gain is not None else (0.30 if dialogue else 0.8)] if music else []) + ([0.5] if sound else [])
    if dialogue:
        args += ["-i", dialogue]
        gains.append(1.0)
    args += ["-map", "0:v:0", "-c:v", "copy"]
    if gains:
        if len(gains) == 1:
            args += ["-map", "1:a:0"]
            if music and music_gain is not None:
                args += ["-af", f"volume={music_gain}"]
        else:
            tracks = [f"[{i+1}:a]volume={gain}[a{i}]" for i,gain in enumerate(gains)]
            mix = "".join(f"[a{i}]" for i in range(len(gains)))
            tracks.append(f"{mix}amix=inputs={len(gains)}:normalize=0,alimiter=limit=0.95:level=0[a]")
            args += ["-filter_complex", ";".join(tracks), "-map", "[a]"]
        args += ["-c:a", "aac", "-b:a", "192k"]
    ffmpeg(*args, "-t", duration, "-movflags", "+faststart", output)


def captions(path, lines, lengths):
    start = 0.0
    entries = []
    for index, (line, seconds) in enumerate(zip(lines, lengths), 1):
        if line.strip():
            line = " ".join(line.split())[:160]
            entries.append(f"{index}\n{timecode(start)} --> {timecode(start + seconds)}\n{line}\n")
        start += seconds
    if entries:
        path.write_text("\n".join(entries), encoding="utf-8")
