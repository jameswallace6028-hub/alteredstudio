"""Single-user browser app. Listens on loopback only."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
from urllib.parse import urlsplit

import engine
import speech
import video

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "exports"
STAGING = ROOT / ".jobs"
TOKEN = secrets.token_hex(24)
PORT = 8190
ORIGIN = f"http://127.0.0.1:{PORT}"
LOCK = threading.Lock()
JOBS = {}
CHARACTERS = ROOT / "characters.json"
MEDIA = {"mp4", "mov", "mkv", "webm", "jpg", "jpeg", "png", "webp", "mp3", "wav", "m4a", "aac", "flac", "ogg"}
IMAGES = {"jpg", "jpeg", "png", "webp"}
MOVIES = {"mp4", "mov", "mkv", "webm"}
AUDIO = {"mp3", "wav", "m4a", "aac", "flac", "ogg"}
STYLE = {
    "cinematic": "Photorealistic cinematic footage, natural lighting and coherent camera motion.",
    "asmr": "Photoreal macro ASMR footage, precise slow movement, tactile surface details, studio light.",
    "music": "Cinematic music video, bold stage lighting, fluid camera motion, rich color.",
    "none": "",
}


def storage_check():
    used = 0
    for path in ROOT.rglob("*"):
        try:
            if not path.is_symlink() and path.is_file():
                used += path.stat().st_size
        except FileNotFoundError:
            continue
    if used > 96_000_000_000 or shutil.disk_usage(ROOT).free < 4_000_000_000:
        raise ValueError("Free some project space before rendering. The app reserves 4 GB for the next job.")


def draft(key):
    if not re.fullmatch(r"[a-f0-9]{32}", key):
        raise ValueError("Invalid project ID.")
    return STAGING / key


def media(work, filename, suffixes):
    if not filename:
        return None
    if not re.fullmatch(r"[0-9]{1,2}\.[a-z0-9]+", filename):
        raise ValueError("Invalid media upload.")
    path = work / filename
    if not path.is_file() or path.suffix[1:] not in suffixes:
        raise ValueError("Unsupported media type or missing upload.")
    return path


def plan(data):
    story = data.get("story", "").strip()
    parts = [part.strip() for part in re.split(r"\n+|(?<=[.!?])\s+", story) if part.strip()]
    if not parts:
        raise ValueError("Enter a story or visual idea first.")
    count = {15: 3, 30: 5, 60: 8}[int(data["duration"])]
    shots = ["establish the setting", "move closer to the subject", "show a tactile detail",
             "follow a clear action", "reveal a change in angle", "show a reaction or consequence",
             "build to the visual payoff", "end on a memorable image"]
    return [{"prompt": f"Shot {i+1}, {shots[i]}. {parts[min(len(parts)-1, i*len(parts)//count)]}",
             "caption": ""} for i in range(count)]


def run_job(key, data):
    work = draft(key)
    start = time.monotonic()
    part = OUT / f"{key}.partial.mp4"
    subtitle = OUT / f"{key}.srt"

    def report(message):
        JOBS[key].update(message=message, elapsed=round(time.monotonic() - start))

    try:
        storage_check()
        scenes = data["scenes"]
        duration = int(data["duration"])
        if duration not in (15, 30, 60) or not 1 <= len(scenes) <= 12:
            raise ValueError("Choose 15, 30 or 60 seconds and between 1 and 12 scenes.")
        style = STYLE[data["style"]]
        mode = data["mode"]
        dimensions = engine.PROFILES[data["profile"]]
        size = {"720": (720, 1280), "1080": (1080, 1920)}[data["size"]]
        lengths = video.split_runtime(duration, len(scenes))
        music = media(work, data.get("music"), AUDIO)
        transcribe = data.get("speech_captions")
        if transcribe and (not music or not (speech.MODEL / ".ready").is_file()):
            raise ValueError("Attach a soundtrack with English speech and run Setup_Captions.command first.")
        reference = media(work, data.get("reference"), IMAGES)
        character = data.get("character", "").strip()
        seed_input = data.get("seed")
        seed = secrets.randbits(32) if seed_input in (None, "") else int(seed_input)
        if not 0 <= seed < 2**32:
            raise ValueError("Seed must be between 0 and 4294967295.")
        if mode not in ("ai", "edit"):
            raise ValueError("Choose an available render mode.")
        directions = [""] * len(scenes)
        if mode == "ai" and data.get("music_direction"):
            if not music:
                raise ValueError("Attach a music track to guide motion.")
            directions = video.music_direction(music, lengths)
        captions = []
        for index, (item, seconds) in enumerate(zip(scenes, lengths)):
            report(f"Preparing scene {index+1} of {len(scenes)}")
            source = media(work, item.get("source"), IMAGES | MOVIES)
            prompt = item.get("prompt", "").strip()
            captions.append(item.get("caption", "") or (prompt if data.get("auto_captions") else ""))
            if mode == "ai" and (source is None or source.suffix[1:] in IMAGES):
                if not prompt:
                    raise ValueError(f"Add a motion prompt for AI scene {index+1}.")
                frames = work / f"frames-{index}"
                source = engine.render(" ".join(filter(None, (style, character, prompt, directions[index]))), seed + index,
                                       dimensions, frames, source or reference,
                                       lambda msg: report(f"Scene {index+1} of {len(scenes)}. {msg}"))
                kind = "frames"
            elif source:
                kind = "image" if source.suffix[1:] in IMAGES else "video"
            else:
                raise ValueError(f"Attach a photo or video for scene {index+1} in edit mode.")
            report(f"Encoding scene {index+1} of {len(scenes)}")
            video.scene(source, work / f"scene-{index}.mp4", seconds, size, kind)
            if kind == "frames":
                shutil.rmtree(frames)
        report("Stitching and exporting MP4")
        video.compose(work, part, lengths, music, data.get("sound", False))
        if transcribe:
            report("Transcribing English speech locally")
            audio = work / "caption-source.wav"
            video.ffmpeg("-stream_loop", "-1", "-i", music, "-vn", "-t", duration,
                         "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", audio)
            process = subprocess.run([os.getenv("ALTERED_WHISPER_PYTHON", sys.executable), str(ROOT / "speech.py"), audio, subtitle],
                                     capture_output=True, text=True, timeout=300)
            if process.returncode:
                raise RuntimeError("Whisper could not read the soundtrack. " + process.stderr[-900:])
        else:
            video.captions(subtitle, captions, lengths)
        part.replace(OUT / f"{key}.mp4")
        message = "Export ready"
        if transcribe and not subtitle.exists():
            message += ". Whisper did not detect English speech."
        JOBS[key].update(state="done", message=message, elapsed=round(time.monotonic()-start),
                         video=f"/exports/{key}.mp4",
                         captions=f"/exports/{key}.srt" if subtitle.exists() else None)
    except Exception as exc:
        part.unlink(missing_ok=True)
        subtitle.unlink(missing_ok=True)
        JOBS[key].update(state="failed", message=str(exc))
        if isinstance(exc, (OSError, KeyError, TypeError)):
            print(repr(exc), flush=True)
    finally:
        shutil.rmtree(work, ignore_errors=True)


class Handler(BaseHTTPRequestHandler):
    def send(self, body, content_type, status=200):
        if isinstance(body, str):
            body = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def json(self, value, status=200):
        self.send(json.dumps(value), "application/json", status)

    def do_GET(self):
        if self.headers.get("Host") != f"127.0.0.1:{PORT}":
            self.send_error(403)
            return
        path = urlsplit(self.path).path
        if path == "/":
            self.send((ROOT / "index.html").read_text().replace("__LOCAL_TOKEN__", TOKEN), "text/html; charset=utf-8")
        elif path.startswith("/api/job/"):
            self.json(JOBS.get(path.rsplit("/", 1)[-1], {"state": "failed", "message": "Job expired."}))
        elif path == "/api/status":
            try:
                with engine.urlopen(engine.URL + "/system_stats", timeout=1):
                    available = True
            except (OSError, TimeoutError):
                available = False
            self.json({"model": available})
        elif path == "/api/characters":
            self.json(json.loads(CHARACTERS.read_text()) if CHARACTERS.exists() else {})
        elif re.fullmatch(r"/exports/[a-f0-9]{32}\.(mp4|srt)", path):
            self.serve_export(OUT / path.rsplit("/", 1)[-1])
        else:
            self.send_error(404)

    def do_HEAD(self):
        if (self.headers.get("Host") == f"127.0.0.1:{PORT}" and
                re.fullmatch(r"/exports/[a-f0-9]{32}\.(mp4|srt)", urlsplit(self.path).path)):
            self.serve_export(OUT / urlsplit(self.path).path.rsplit("/", 1)[-1])
        else:
            self.send_error(404)

    def serve_export(self, path):
        try:
            file = path.open("rb")
        except FileNotFoundError:
            self.send_error(404)
            return
        with file:
            size = os.fstat(file.fileno()).st_size
            start, end = 0, size - 1
            header = self.headers.get("Range")
            if header:
                match = re.fullmatch(r"bytes=(\d+)-(\d*)", header)
                if not match:
                    self.send_error(416)
                    return
                start = int(match[1])
                end = min(int(match[2] or end), end)
                if start > end:
                    self.send_error(416)
                    return
            self.send_response(206 if header else 200)
            if header:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Type", mimetypes.guess_type(path.name)[0] or "application/octet-stream")
            self.send_header("Content-Length", str(end - start + 1))
            self.end_headers()
            if self.command == "HEAD":
                return
            file.seek(start)
            remaining = end - start + 1
            while remaining:
                chunk = file.read(min(remaining, 1024 * 1024))
                if not chunk:
                    break
                self.wfile.write(chunk)
                remaining -= len(chunk)

    def do_POST(self):
        if (self.headers.get("Host") != f"127.0.0.1:{PORT}" or
                self.headers.get("Origin") != ORIGIN or
                self.headers.get("X-Local-Token") != TOKEN):
            self.send_error(403)
            return
        try:
            path = urlsplit(self.path).path
            size = int(self.headers["Content-Length"])
            if path.startswith("/api/upload/"):
                _, _, _, key, filename = path.split("/")
                self.upload(key, filename, size)
                return
            if not 0 < size <= 256_000:
                raise ValueError("Project settings are too large.")
            data = json.loads(self.rfile.read(size))
            if path == "/api/plan":
                self.json(plan(data))
            elif path == "/api/characters":
                name, description = data["name"].strip(), data["description"].strip()
                if not name or not description or len(name) > 80 or len(description) > 2000:
                    raise ValueError("Provide a short character name and description.")
                with LOCK:
                    entries = json.loads(CHARACTERS.read_text()) if CHARACTERS.exists() else {}
                    entries[name] = description
                    temporary = CHARACTERS.with_suffix(".tmp")
                    temporary.write_text(json.dumps(entries, indent=2))
                    temporary.replace(CHARACTERS)
                self.json(entries)
            elif path == "/api/render":
                key = data["key"]
                work = draft(key)
                with LOCK:
                    if key in JOBS or any(job["state"] == "running" for job in JOBS.values()):
                        raise ValueError("A render is already active. Wait for it to finish.")
                    work.mkdir(exist_ok=True)
                    JOBS[key] = {"state": "running", "message": "Starting export"}
                    threading.Thread(target=run_job, args=(key, data), daemon=True).start()
                self.json({"key": key}, 202)
            else:
                self.send_error(404)
        except (ValueError, KeyError, OSError, TypeError) as exc:
            self.json({"error": str(exc)}, 400)

    def upload(self, key, filename, size):
        work = draft(key)
        if (not re.fullmatch(r"[0-9]{1,2}\.[a-z0-9]+", filename) or
                filename.split(".")[-1] not in MEDIA or not 0 < size <= 150_000_000):
            raise ValueError("Use a supported media file under 150 MB.")
        if filename.split(".")[-1] in IMAGES and size > 15_000_000:
            raise ValueError("Use a reference image under 15 MB.")
        with LOCK:
            if key in JOBS:
                raise ValueError("This render has already started.")
            storage_check()
            work.mkdir(exist_ok=True)
            dest = work / filename
            try:
                with dest.open("wb") as file:
                    remaining = size
                    self.connection.settimeout(30)
                    while remaining:
                        chunk = self.rfile.read(min(remaining, 1024*1024))
                        if not chunk:
                            raise ValueError("The upload ended early.")
                        file.write(chunk)
                        remaining -= len(chunk)
            except Exception:
                dest.unlink(missing_ok=True)
                raise
        self.json({"filename": filename})


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    STAGING.mkdir(exist_ok=True)
    for old in STAGING.iterdir():
        if old.is_dir() and not old.is_symlink() and re.fullmatch("[0-9a-f]{32}", old.name):
            shutil.rmtree(old)
    print(f"Altered Studio is ready at {ORIGIN}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
