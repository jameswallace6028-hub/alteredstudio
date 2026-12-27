"""Local storyboard HTTP application; retains v1 editor at /legacy."""
import json
import mimetypes
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from urllib.parse import urlsplit

import app
import engine
import detail
import director
import quality_review
import dialogue
import speech
import storyboard as board
import studio_models as models
import video
import voice_synth

app.PORT = int(os.environ.get("ALTERED_STUDIO_PORT", "8192"))
app.ORIGIN = f"http://127.0.0.1:{app.PORT}"
HOST = f"127.0.0.1:{app.PORT}"
EXPORTS = board.ROOT / "exports"


def find_scene(p, sid):
    for index, s in enumerate(p["scenes"]):
        if s["id"] == sid:
            return index, s
    raise ValueError("Scene does not exist.")


def last_frame(clip, destination):
    # Read a short window to bound the memory consumed by reversing frames.
    try:
        video.ffmpeg("-sseof", "-0.35", "-i", clip, "-vf", "reverse",
                     "-frames:v", 1, "-threads", 1, destination)
        if destination.is_file():
            return
    except RuntimeError:
        pass
    video.ffmpeg("-i", clip, "-vf", "reverse", "-frames:v", 1,
                 "-threads", 1, destination)


def normalization(source, target, seconds, size, fps, interpolate=False):
    width, height = size
    scale = (f"scale={width}:{height}:force_original_aspect_ratio=increase:"
             f"force_divisible_by=2:flags=lanczos,crop={width}:{height},setsar=1")
    # Estimate motion at native size, before expanding to the output canvas.
    rate = f"minterpolate=fps={fps}:mi_mode=mci" if interpolate else f"fps={fps}"
    filters = f"tpad=stop_mode=clone:stop_duration=0.25,{rate},{scale}"
    video.ffmpeg("-i", source, "-vf", filters, "-frames:v", round(seconds*fps),
                 "-an", "-c:v", "libx264", "-threads", 2, "-preset", "fast",
                 "-crf", 17, "-pix_fmt", "yuv420p", "-movflags", "+faststart", target)


def render(p, data, work, report):
    index, scene = find_scene(p, data["scene"])
    if data.get("director") or scene.get("audio_input"):
        director.require_voice(p, scene["id"])
    voice_take = board.voice_take(scene, board.characters(), approved=True)
    ref, key, _, prompt = board.resolve(p, index)[index]
    if not scene["imported"] and not scene["beat"]:
        raise ValueError("Enter the scene's action before rendering.")
    if scene["anchor"] == "previous" and not ref and not scene["imported"]:
        raise ValueError("Render the previous shot first, or choose a different starting image.")
    cid = board.uid()
    clip, end = work / "new.mp4", work / "end.png"
    fps = 24
    speech_path = None
    if scene["imported"]:
        frames = round(scene["duration"] * 24)
        video.ffmpeg("-ss", scene.get("clip_in", 0), "-i", board.ASSETS / scene["imported"], "-vf",
                     "scale='min(iw,720)':'min(ih,1280)':force_original_aspect_ratio=decrease:force_divisible_by=2,"
                     "fps=24",
                     "-frames:v", frames, "-an", "-c:v", "libx264", "-threads", 2,
                     "-pix_fmt", "yuv420p", "-movflags", "+faststart", clip)
        available = video.frame_count(clip)
        if available < frames - 1:
            raise ValueError(f"Only {available/24:.2f} seconds are available after Video in. "
                             "Shorten this shot or choose a longer source.")
        frames = available
        width = height = None
    else:
        settings = board.parameters(scene)
        frames, fps = settings["frames"], settings["fps"]
        width, height = settings["width"], settings["height"]
        def prepare_reference(source, name):
            target = work / name
            if scene.get("clean_reference") and scene["model"] in board.MLX_MODELS:
                # Crop at source resolution and let the MLX encoder perform the resize.
                filters = (f"crop='min(iw,ih*{width}/{height})':'min(ih,iw*{height}/{width})',"
                           "scale='min(iw,1080)':'min(ih,1920)':force_original_aspect_ratio=decrease:"
                           "force_divisible_by=2:flags=lanczos")
            else:
                filters = (f"scale={width}:{height}:force_original_aspect_ratio=increase:"
                           f"force_divisible_by=2:flags=lanczos,crop={width}:{height}")
            video.ffmpeg("-i", source, "-vf", filters, "-frames:v", 1, "-threads", 1, target)
            return target

        reference = None
        if ref:
            source = (board.CLIPS / (ref[5:] + ".png") if ref.startswith("clip:") else board.ASSETS / ref)
            reference = prepare_reference(source, "anchor.png")
        end_ref = (prepare_reference(board.ASSETS / scene["end_reference"], "end-anchor.png")
                   if scene.get("end_reference") else None)
        extra = {"end_reference":end_ref} if end_ref else {}
        if scene.get("lip_sync"):
            report("Preparing the selected voice for lip sync.")
            if voice_take:
                speech_path = work / "approved-speech.wav"
                shutil.copyfile(board.ASSETS / voice_take["asset"], speech_path)
            else:
                speech_path = dialogue.track(work, [scene], [frames/fps], board.characters())
            raw_clip = work / "speech-driven.mp4"
            speaker = board.characters().get(scene.get("speaker"), {}).get("name")
            direction = f"Only {speaker} speaks. Other people keep their lips still." if speaker else "Only the main subject speaks."
            models.render(prompt + " " + direction + " Visible natural articulation follows the spoken line.",
                          settings, work / "frames", reference, raw_clip, report, speech=speech_path, **extra)
            video.ffmpeg("-i", raw_clip, "-i", speech_path, "-map", "0:v:0", "-map", "1:a:0",
                         "-c:v", "copy", "-c:a", "aac", "-movflags", "+faststart", clip)
        else:
            models.render(prompt, settings, work / "frames", reference, clip, report, **extra)
        if reference:
            shutil.copyfile(reference, board.CLIPS / (cid + "-anchor.png"))
    if voice_take and not speech_path:
        preview = work / "with-voice.mp4"
        video.ffmpeg("-i", clip, "-i", board.ASSETS / voice_take["asset"], "-map", "0:v:0",
                     "-map", "1:a:0", "-t", frames/fps, "-c:v", "copy", "-c:a", "aac",
                     "-movflags", "+faststart", preview)
        preview.replace(clip)
    last_frame(clip, end)
    review = quality_review.measure(clip)
    end.replace(board.CLIPS / (cid + ".png"))
    clip.replace(board.CLIPS / (cid + ".mp4"))
    if speech_path:
        speech_path.replace(board.CLIPS / (cid + "-speech.wav"))
    scene["versions"].append({"id":cid, "key":key, "seconds":frames/fps, "width":width,
                              "height":height, "anchor":ref, "prompt":prompt, "review":review})
    scene["approved"] = ""
    scene["take"] = ""
    board.commit(p)
    return {"project":board.view(p)}


def render_all(p, data, work, report):
    if data.get("director"):
        director.require_voice(p)
    count = len(p["scenes"])
    for index, scene in enumerate(p["scenes"]):
        if board.resolve(p, index)[index][2]:
            continue
        if not (scene["beat"] or scene["imported"]):
            continue
        label = f"Shot {index+1} of {count}"
        report(label)
        try:
            with tempfile.TemporaryDirectory(dir=work) as temp:
                render(p, {"scene":scene["id"], "director":data.get("director")}, Path(temp), lambda message: report(f"{label} · {message}"))
        except (RuntimeError, ValueError, OSError) as exc:
            return {"project":board.view(p), "notice":f"{label} stopped. Finished shots were saved. {exc}"}
    return {"project":board.view(p), "notice":"Batch complete. Review newly rendered shots."}


def still(p, data, work, report):
    index, scene = find_scene(p, data["scene"])
    if not scene["beat"]:
        raise ValueError("Enter a scene action to describe the starting image.")
    report("Creating a reference still with Z-Image Turbo.")
    target = work / "still.png"
    models.image("A single establishing photograph before the movement begins. "
                 + board.prompt(p, scene), scene["seed"], target)
    name = board.uid() + ".png"
    target.replace(board.ASSETS / name)
    scene.update(reference=name, anchor="auto")
    board.commit(p)
    return {"project":board.view(p)}


def export(p, data, work, report):
    if data.get("director"):
        director.require_voice(p)
    size = {"720": (720,1280), "1080": (1080,1920)}[data["size"]]
    fps = int(data["fps"])
    if fps not in (24,30,48,60):
        raise ValueError("Unsupported export frame rate.")
    interpolate = bool(data.get("interpolate")) and fps > 24
    versions = board.resolve(p, len(p["scenes"])-1)
    lengths = []
    for index, (_, _, version, _) in enumerate(versions):
        if not version or p["scenes"][index]["approved"] != version["id"]:
            raise ValueError(f"Render and approve scene {index+1} before exporting.")
        report(f"Preparing scene {index+1} of {len(versions)}")
        seconds = round(version["seconds"]*fps)/fps
        lengths.append(seconds)
        source = board.CLIPS / (version["id"]+".mp4")
        if data.get("detail"):
            report(f"Enhancing native detail in scene {index+1} of {len(versions)}")
            enhanced = work / "enhanced.mp4"
            detail.enhance(source, enhanced, video.FFMPEG)
            source = enhanced
        normalization(source, work / f"scene-{index}.mp4", seconds,size,fps,interpolate)
        if data.get("detail"):
            source.unlink()
    report("Stitching approved shots")
    name = board.uid()
    output = work / (name + ".mp4")
    music = board.ASSETS / p["music"] if p["music"] else None
    spoken_sources = []
    for scene, (_, _, version, _) in zip(p["scenes"], versions):
        take = board.voice_take(scene, board.characters(), approved=True)
        if scene.get("lip_sync"):
            source = board.CLIPS / (version["id"] + "-speech.wav")
        else:
            source = board.ASSETS / take["asset"] if take else None
        spoken_sources.append(source)
    spoken = dialogue.track(work, p["scenes"], lengths, board.characters(), spoken_sources)
    mix_music = music
    if music and data.get("director"):
        total = sum(lengths)
        start, stop, volume = (float(p.get(key, default)) for key, default in
                               (("music_at", 0), ("music_stop", 0), ("music_gain", .25)))
        if not 0 <= start < total or not 0 <= volume <= 2 or (stop and not start < stop <= total):
            raise ValueError("Set the soundtrack start and end inside the export duration.")
        if volume:
            segment = work / "music-segment.wav"
            mix_music = work / "music-mix.wav"
            video.ffmpeg("-i", music, "-vn", "-t", (stop or total)-start,
                         "-ar", 48000, "-ac", 2, segment)
            filters = f"volume={volume},adelay={round(start*48000)}S:all=1,apad"
            video.ffmpeg("-i", segment, "-af", filters, "-t", total, mix_music)
        else:
            mix_music = None
    video.compose(work, output, lengths, mix_music, bool(data.get("sound")), spoken,
                  music_gain=1.0 if data.get("director") else None)
    srt = work / (name + ".srt")
    if data.get("speech"):
        if not music or not (speech.MODEL / ".ready").is_file():
            raise ValueError("Attach a soundtrack and install Whisper before choosing speech captions.")
        wav = work / "speech.wav"
        video.ffmpeg("-stream_loop","-1","-i",music,"-t",sum(lengths),"-vn","-ac",1,"-ar",16000,"-c:a","pcm_s16le",wav)
        subprocess.run([os.getenv("ALTERED_WHISPER_PYTHON",sys.executable), str(app.ROOT/"speech.py"), wav, srt], check=True, timeout=300)
    else:
        director.write_captions(srt,p,lengths)
    output.replace(EXPORTS / output.name)
    if srt.is_file():
        srt.replace(EXPORTS / srt.name)
    result={"video":"/studio/export/"+output.name,
            "captions":"/studio/export/"+srt.name if (EXPORTS/srt.name).exists() else None}
    p["last_export"] = result
    board.commit(p)
    return result | {"project":board.view(p)}


def job(key, action, p, data):
    def report(message):
        app.JOBS[key].update(message=message)
    try:
        app.storage_check()
        with tempfile.TemporaryDirectory(prefix="render-", dir=board.ROOT) as temp:
            result = action(p, data, Path(temp), report)
        app.JOBS[key].update(state="done", message="Ready", **result)
    except Exception as exc:
        print(repr(exc), flush=True)
        app.JOBS[key].update(state="failed",message=str(exc))


def media_path(path):
    match = re.fullmatch(r"/studio/(asset|clip|export)/([a-f0-9]{32}(?:-anchor)?\.[a-z0-9]{2,4})", path)
    if match:
        folder = {"asset":board.ASSETS,"clip":board.CLIPS,"export":EXPORTS}[match[1]]
        return folder / match[2]


class Handler(app.Handler):
    def do_GET(self):
        if self.headers.get("Host") != HOST:
            self.send_error(403)
            return
        route = urlsplit(self.path).path
        try:
            if route == "/director":
                self.send((app.ROOT / "director.html").read_text().replace("__LOCAL_TOKEN__", app.TOKEN), "text/html; charset=utf-8")
            elif route == "/":
                self.send((app.ROOT / "studio.html").read_text().replace("__LOCAL_TOKEN__", app.TOKEN), "text/html; charset=utf-8")
            elif route == "/legacy":
                self.send((app.ROOT / "index.html").read_text().replace("__LOCAL_TOKEN__", app.TOKEN), "text/html; charset=utf-8")
            elif route == "/studio/list":
                items = [board.read(path) for path in board.PROJECTS.glob("*.json")]
                self.json({"projects":[{"id":p["id"],"title":p["title"]} for p in items],
                           "characters":list(board.characters().values()),
                           "ai_voices":voice_synth.AI_VOICES, "ai_voices_ready":voice_synth.available(),
                           "q8":(models.RUNTIME/"quality.ready").is_file(), "detail":detail.available(), "mlx":(models.RUNTIME/"video.ready").is_file(), "still":(models.RUNTIME/"image.ready").is_file()})
            elif route.startswith("/studio/project/"):
                self.json(board.view(board.get(route.rsplit("/",1)[-1])))
            elif media := media_path(route):
                if media.suffix[1:] in app.IMAGES and media.is_file():
                    self.send(media.read_bytes(), mimetypes.guess_type(media)[0] or "application/octet-stream")
                else:
                    self.serve_export(media)
            else:
                super().do_GET()
        except (OSError,ValueError,KeyError,TypeError) as exc:
            self.json({"error":str(exc)},400)

    def do_HEAD(self):
        if self.headers.get("Host") == HOST and (media := media_path(urlsplit(self.path).path)):
            self.serve_export(media)
        else:
            super().do_HEAD()

    def upload_asset(self, suffix, size):
        if suffix not in app.MEDIA or not 0 < size <= (15_000_000 if suffix in app.IMAGES else 150_000_000):
            raise ValueError("Upload a supported image under 15 MB or video/audio under 150 MB.")
        app.storage_check()
        name = board.uid()+"."+suffix
        target = board.ASSETS / name
        temp = target.with_suffix(".part")
        self.connection.settimeout(30)
        try:
            with temp.open("wb") as file:
                while size:
                    chunk = self.rfile.read(min(size,1024*1024))
                    if not chunk:
                        raise ValueError("Upload ended early.")
                    file.write(chunk)
                    size -= len(chunk)
            temp.replace(target)
        finally:
            temp.unlink(missing_ok=True)
        return {"name":name}

    def do_POST(self):
        route = urlsplit(self.path).path
        if not route.startswith("/studio/"):
            return super().do_POST()
        if (self.headers.get("Host") != HOST or self.headers.get("Origin") != app.ORIGIN
                or self.headers.get("X-Local-Token") != app.TOKEN):
            self.send_error(403)
            return
        try:
            size = int(self.headers["Content-Length"])
            if route.startswith("/studio/upload/"):
                return self.json(self.upload_asset(route.rsplit("/",1)[1], size))
            if not 0 < size <= 256_000:
                raise ValueError("Invalid request size.")
            data = json.loads(self.rfile.read(size))
            with app.LOCK:
                if any(j["state"]=="running" for j in app.JOBS.values()):
                    raise ValueError("Wait for the active render before editing.")
                if route == "/studio/plan":
                    return self.json(board.plan(data["story"], int(data["count"]),
                                                bool(data.get("llm")), data.get("bible")))
                if route == "/studio/new":
                    return self.json(board.view(board.new(data.get("title"))))
                if route == "/studio/save":
                    return self.json(board.view(board.save(data)))
                if route == "/studio/character":
                    return self.json(board.save_character(data))
                if route == "/studio/sample":
                    return self.json(board.view(director.sample()))
                p = board.get(data["id"])
                if p["rev"] != data.get("rev"):
                    raise ValueError("Reload the project before continuing.")
                if route == "/studio/approve":
                    index, scene = find_scene(p, data["scene"])
                    version = board.resolve(p,index)[index][2]
                    if not version:
                        raise ValueError("Render the current settings before approving.")
                    scene["approved"] = version["id"] if data["approve"] else ""
                    board.commit(p)
                    return self.json(board.view(p))
                if route == "/studio/voice/approve":
                    _, scene = find_scene(p, data["scene"])
                    take = board.voice_take(scene, board.characters())
                    if not take:
                        raise ValueError("Prepare a voice before approving it.")
                    take["approved"] = bool(data.get("approve"))
                    board.commit(p)
                    return self.json(board.view(p))
                actions = {"/studio/voice/prepare":director.prepare_voice, "/studio/voice/prepare-missing":director.prepare_missing_voices, "/studio/shot-package":director.handoff, "/studio/render":render, "/studio/render-all":render_all, "/studio/still":still, "/studio/export":export}
                if route not in actions:
                    return self.send_error(404)
                key = board.uid()
                app.JOBS[key] = {"state":"running","message":"Starting"}
                threading.Thread(target=job,args=(key,actions[route],p,data),daemon=True).start()
                self.json({"key":key},202)
        except (OSError,ValueError,KeyError,TypeError) as exc:
            self.json({"error":str(exc)},400)


if __name__ == "__main__":
    for directory in (board.PROJECTS, board.ASSETS, board.CLIPS, EXPORTS, app.OUT, app.STAGING):
        directory.mkdir(parents=True,exist_ok=True)
    print(f"Altered Studio 2 is ready at {app.ORIGIN}",flush=True)
    app.ThreadingHTTPServer(("127.0.0.1",app.PORT),Handler).serve_forever()
