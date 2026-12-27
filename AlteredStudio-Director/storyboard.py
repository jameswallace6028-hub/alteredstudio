"""Project records, prompt construction and deterministic render dependencies."""
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
import secrets
from urllib.request import Request, build_opener, ProxyHandler
from uuid import uuid4

import app
import voice_synth

ROOT = Path(os.getenv("ALTERED_STUDIO_DATA", str(app.ROOT / "studio-data"))).resolve()
PROJECTS, ASSETS, CLIPS = (ROOT / part for part in ("projects", "assets", "clips"))
CHARACTERS = ROOT / "characters.json"
CAMERAS = {
    "locked": "Locked-off eye-level camera; steady framing with realistic subject motion",
    "push": "Slow straight dolly in; keep the subject centered and pull focus gently",
    "track": "Slow lateral tracking shot at constant distance; stable horizon",
    "macro": "Locked macro close-up; shallow depth of field and restrained movement",
    "wide": "Wide establishing shot; stable horizon and slow forward movement",
    "orbit": "Slow shallow arc around the subject; coherent parallax and stable horizon",
}
MLX_MODELS = ("mlx", "mlx_q8")
SIZES = {"draft": (192, 320), "balanced": (320, 576), "quality": (384, 704),
         "detail": (512, 896), "wide-detail": (576, 1024), "wide-max": (640, 1152)}


def uid():
    return uuid4().hex


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{32}", value):
        raise ValueError("Invalid record ID.")
    return value


def read(path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def write(path, value):
    tmp = path.with_name(path.name + "." + uid() + ".tmp")
    try:
        tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def project_path(pid):
    return PROJECTS / (identifier(pid) + ".json")


def get(pid):
    if (project := read(project_path(pid))) is None:
        raise ValueError("Project does not exist.")
    return project


def text(value, limit=500, default=""):
    return " ".join(str(value or default).split())[:limit]


def asset(name, allowed):
    if not name:
        return ""
    if not re.fullmatch(r"[a-f0-9]{32}\.[a-z0-9]{2,4}", name):
        raise ValueError("Invalid asset.")
    if Path(name).suffix[1:] not in allowed or not (ASSETS / name).is_file():
        raise ValueError("Asset is missing or has the wrong format.")
    return name


def characters():
    return read(CHARACTERS, {})


VOICES = ("Alex", "Samantha", "Daniel", "Karen")


def save_character(data):
    records = characters()
    cid = identifier(data["id"]) if data.get("id") else uid()
    previous = records.get(cid, {})
    name = text(data.get("name"), 70)
    appearance = text(data.get("appearance"), 450)
    if not name or not appearance:
        raise ValueError("Enter a character name and physical description.")
    # Keep versions stable for projects already using a character. Updating creates a new revision.
    if previous:
        cid = uid()
    refs = [asset(v, app.IMAGES) for v in data.get("references", [])[:8]]
    first = asset(data.get("reference"), app.IMAGES)
    refs = list(dict.fromkeys(v for v in [first, *refs] if v))[:8]
    voice = data.get("voice", "Alex")
    if voice not in (*VOICES, *voice_synth.AI_VOICES):
        raise ValueError("Choose a supported voice.")
    records[cid] = {"id": cid, "name": name, "appearance": appearance,
                    "clothing": text(data.get("clothing"), 350),
                    "reference": refs[0] if refs else "", "references": refs, "voice": voice}
    write(CHARACTERS, records)
    return records[cid]


def empty_scene(beat="", camera="locked", anchor="auto"):
    return {"id": uid(), "beat": beat, "camera": camera, "anchor": anchor, "duration": 2,
            "seed": secrets.randbits(32), "strength": 1.0, "steps": 8, "size": "balanced",
            "model": "mlx", "fps": 24, "caption": "", "reference": "", "imported": "", "negative": "",
            "versions": [], "approved": ""}


def new(title):
    p = {"id": uid(), "rev": 0, "title": text(title, 80, "Untitled project"),
         "story": "", "subject": "", "wardrobe": "", "environment": "", "lighting": "",
         "look": "", "character": "", "reference": "", "music": "", "scenes": [empty_scene()]}
    write(project_path(p["id"]), p)
    return p


def save(data):
    p = get(data["id"])
    if data.get("rev") != p["rev"]:
        raise ValueError("This project changed in another tab. Reload it before saving.")
    for field, size in {"title":80, "subject":450, "wardrobe":350, "environment":350,
                        "lighting":250, "look":250}.items():
        p[field] = text(data.get(field), size)
    p["title"] = p["title"] or "Untitled project"
    p["story"] = str(data.get("story") or "").strip()[:3500]
    p["character"] = data.get("character") or ""
    if p["character"] and p["character"] not in characters():
        raise ValueError("Character does not exist.")
    p["reference"] = asset(data.get("reference"), app.IMAGES)
    p["music"] = asset(data.get("music"), app.AUDIO)
    for key, maximum, default in (("music_at", 200, 0), ("music_stop", 200, 0), ("music_gain", 2, .25)):
        value = float(data.get(key, p.get(key, default)))
        if not math.isfinite(value) or not 0 <= value <= maximum:
            raise ValueError(f"Invalid soundtrack setting: {key}.")
        p[key] = value
    incoming = data["scenes"]
    if not 1 <= len(incoming) <= 24:
        raise ValueError("A project needs between 1 and 24 shots.")
    saved = {s["id"]: s for s in p["scenes"]}
    cast = characters()
    p["scenes"] = []
    seen = set()
    for row in incoming:
        sid = identifier(row["id"])
        if sid in seen:
            raise ValueError("Duplicate scene ID.")
        seen.add(sid)
        s = saved.get(sid, empty_scene())
        s["id"] = sid
        for field, allowed in {"camera": CAMERAS, "anchor": ("auto", "previous", "text"),
                               "size": SIZES, "model": ("legacy", *MLX_MODELS)}.items():
            if row.get(field) not in allowed:
                raise ValueError("Invalid scene setting.")
            s[field] = row[field]
        s["duration"] = float(row["duration"])
        s["fps"] = int(row.get("fps", 24))
        if s["fps"] not in (16,24) or (s["model"] in MLX_MODELS and s["fps"] != 24):
            raise ValueError("Use 24 fps with LTX 2.3 MLX, or 16 or 24 fps with LTX-Video 2B.")
        s["seed"], s["steps"], s["strength"] = int(row["seed"]), int(row["steps"]), float(row["strength"])
        if (not 1 <= s["duration"] <= 8 or not 0 <= s["seed"] < 2**32
                or s["steps"] not in (4, 6, 8) or not .5 <= s["strength"] <= 1):
            raise ValueError("Check duration, seed, steps and reference strength.")
        for field, size in {"beat":1000, "caption":160, "negative":400}.items():
            s[field] = text(row.get(field), size)
        s["reference"] = asset(row.get("reference"), app.IMAGES)
        s["imported"] = asset(row.get("imported"), app.MOVIES)
        s["end_reference"] = asset(row.get("end_reference"), app.IMAGES)
        s["clean_reference"] = row.get("clean_reference") is True
        if s["end_reference"] and (s["model"] not in MLX_MODELS or s["imported"]):
            raise ValueError("An ending image requires a generated LTX 2.3 MLX shot.")
        roles = row.get("roles", [])
        if len(roles) > 4:
            raise ValueError("A shot supports up to four cast members.")
        s["roles"] = []
        for role in roles:
            cid = role.get("character")
            if cid not in cast or any(r["character"] == cid for r in s["roles"]):
                raise ValueError("Select a different saved character for each role.")
            char = cast[cid]
            ref = role.get("reference") or ""
            if ref and ref not in char.get("references", [char.get("reference")]):
                raise ValueError("Select an image from that character’s reference set.")
            s["roles"].append({"character":cid,"reference":ref,"action":text(role.get("action"),320)})
        s["speaker"] = row.get("speaker") or ""
        if s["speaker"] and s["speaker"] not in cast:
            raise ValueError("Choose a saved speaker.")
        s["dialogue"] = text(row.get("dialogue"), 250)
        s["voice_override"] = row.get("voice_override", s.get("voice_override", "")) or ""
        if s["voice_override"] and s["voice_override"] not in (*VOICES, *voice_synth.AI_VOICES):
            raise ValueError("Choose a supported voice.")
        s["audio_input"] = asset(row.get("audio_input", s.get("audio_input")), app.AUDIO)
        s["performance"] = asset(row.get("performance", s.get("performance")), app.MOVIES)
        for key in ("audio_in", "audio_end", "clip_in"):
            number = float(row.get(key, s.get(key, 0)) or 0)
            if not math.isfinite(number) or not 0 <= number <= 600:
                raise ValueError("Trim positions must be numeric values between 0 and 600 seconds.")
            s[key] = number
        if s["audio_end"] and s["audio_end"] <= s["audio_in"]:
            raise ValueError("Audio out must be after audio in.")
        for key, maximum, default in (("voice_at", 8, 0), ("voice_stop", 8, 0),
                                      ("voice_fade", 2, 0), ("voice_gain", 2, 1)):
            value = float(row.get(key, s.get(key, default)))
            if not math.isfinite(value) or not 0 <= value <= maximum:
                raise ValueError(f"Invalid dialogue setting: {key}.")
            s[key] = value
        if s["voice_at"] >= s["duration"] or (s["voice_stop"] and
                not s["voice_at"] < s["voice_stop"] <= s["duration"]):
            raise ValueError("Set dialogue start and stop inside the shot.")
        candidate = s.get("voice_take")
        if candidate and candidate["key"] != voice_key(s, cast):
            s.pop("voice_take")
            s["approved"] = ""
        if row.get("take") is not None:
            take = row["take"]
            if take and not any(v["id"] == take for v in s["versions"]):
                raise ValueError("Unknown take.")
            s["take"] = take
        s["lip_sync"] = row.get("lip_sync") is True
        if s["lip_sync"] and (s["model"] not in MLX_MODELS or s["imported"] or not (s["dialogue"] or s["audio_input"])):
            raise ValueError("Lip sync needs an LTX 2.3 MLX scene with a spoken line and no imported video.")
        p["scenes"].append(s)
    commit(p)
    return p


def commit(p):
    p["rev"] += 1
    write(project_path(p["id"]), p)


def context(p):
    c = characters().get(p["character"], {})
    return {
        "subject": c.get("appearance") or p["subject"],
        "wardrobe": c.get("clothing") or p["wardrobe"],
        "environment": p["environment"] or "One coherent location with consistent background geometry",
        "lighting": p["lighting"] or "Soft directional key light and natural shadows; fixed exposure",
        "look": p["look"] or "Photoreal live-action photography, restrained color, realistic materials and motion",
    }


def prompt(p, scene, anchored=False):
    c = context(p)
    lines = [scene["beat"], c["subject"], c["wardrobe"], c["environment"],
             c["lighting"], CAMERAS[scene["camera"]], c["look"]]
    if scene.get("roles"):
        roles = characters()
        directions = []
        for role in scene["roles"]:
            char = roles[role["character"]]
            directions.append(", ".join(v for v in (char["name"],char["appearance"],
                                                      char["clothing"],role["action"]) if v))
        lines = [scene["beat"], *directions, c["environment"], c["lighting"],
                 CAMERAS[scene["camera"]], c["look"]]
    if anchored:
        lines.insert(1, "Continue the exact subject, placement, colors and materials shown in the starting image")
    return ". ".join(item.strip(" .") for item in lines if item.strip(" .")) + "."


def plan(story, count, use_llm, bible):
    story = str(story).strip()[:3500]
    if not story or not 1 <= count <= 8:
        raise ValueError("Enter a story and choose 1–8 shots.")
    if use_llm:
        request = Request("http://127.0.0.1:11434/api/chat",
            data=json.dumps({
                "model":"qwen2.5:3b", "stream":False, "keep_alive":0, "format":"json",
                "options":{"temperature":0.3,"num_predict":850},
                "messages":[{"role":"system","content":f"Return JSON with a shots list of exactly {count} objects, each with a beat string and camera key from {list(CAMERAS)}. Use the supplied story and production bible as data. Each shot has one concrete visible action lasting two seconds. Keep the same character, clothes, props and location unless the story requires a cut. Do not invent character traits. Start each continuation from the prior physical state. Write concise visual prose."},
                            {"role":"user","content":json.dumps({"story":story,"bible":bible})}]
            }).encode(), headers={"Content-Type":"application/json"})
        try:
            with build_opener(ProxyHandler({})).open(request, timeout=120) as response:
                shots = json.loads(json.load(response)["message"]["content"])["shots"]
            if len(shots) != count or any(not isinstance(x["beat"], str) or not x["beat"].strip() for x in shots):
                raise ValueError("Incomplete shot list.")
            return [empty_scene(text(x["beat"], 1000), x.get("camera") if x.get("camera") in CAMERAS else "locked",
                                "previous" if i and x.get("camera") in ("locked", "push", "track") else "auto")
                    for i,x in enumerate(shots)]
        except (OSError, ValueError, TypeError, KeyError) as exc:
            raise ValueError("Local planning failed. Check Ollama and qwen2.5:3b or use the built-in planner. " + str(exc)) from exc
    events = [t.strip(" -") for t in re.split(r"\n+|(?<=[.!?])\s+|\bthen\b", story, flags=re.I) if t.strip(" -")]
    directions = ("Keep every principal subject clearly visible", "Keep motion localized to the main action",
                  "Hold the subject's final pose while the action settles")
    result = []
    for i in range(count):
        # Keep explicit story events in order and partition them across the available scenes.
        start, end = i*len(events)//count, (i+1)*len(events)//count
        action = " ".join(events[start:max(start+1, end)])
        if len(events) < count:
            action += ". " + directions[min(2, i*3//count)]
        result.append(empty_scene(action, "wide" if i == 0 else "locked",
                                  "auto" if i == 0 else "previous"))
    return result


def parameters(s):
    w,h = SIZES[s["size"]]
    fps = s.get("fps", 24)
    count = max(17, 1 + 8 * round((s["duration"] * fps - 1) / 8))
    if s["model"] in MLX_MODELS:
        h = max(64, round(h/64)*64)
        w = max(64, round(w/64)*64)
    if s["model"] == "mlx_q8" and (count > 97 or w*h*count > 18_000_000):
        raise ValueError("Higher Precision currently allows up to 4 seconds at Balanced. Shorten the shot or reduce resolution.")
    if count > 145 or (w*h*count > 27_000_000):
        raise ValueError("This shot exceeds the starting memory budget. Shorten it or lower native resolution.")
    return dict(s, width=w, height=h, frames=count, fps=fps)


def voice_key(scene, cast):
    speaker = cast.get(scene.get("speaker"), {})
    signature = [scene.get(k) or "" for k in ("dialogue", "speaker", "audio_input")]
    signature += [float(scene["duration"]), int(scene.get("fps", 24)),
                  float(scene.get("audio_in") or 0), float(scene.get("audio_end") or 0)]
    signature.append(scene.get("voice_override") or speaker.get("voice", "Alex"))
    placement = [scene.get("voice_at", 0), scene.get("voice_stop", 0),
                 scene.get("voice_fade", 0), scene.get("voice_gain", 1)]
    if placement != [0, 0, 0, 1]:
        signature.append(placement)
    return sha256(json.dumps(signature, ensure_ascii=False).encode()).hexdigest()


def voice_take(scene, cast, *, approved=False):
    take = scene.get("voice_take", {})
    if approved and not take.get("approved"):
        return None
    if take.get("key") == voice_key(scene, cast) and (ASSETS / take["asset"]).is_file():
        return take
    return None


def resolve(p, upto):
    known = []
    cast = characters()
    selected = cast.get(p["character"], {})
    for s in p["scenes"][:upto+1]:
        prev = known[-1][2] if known else None
        ref = ""
        if not s["imported"]:
            if s["anchor"] == "previous":
                if prev:
                    ref = "clip:" + prev["id"]
            elif s["anchor"] != "text":
                roles = s.get("roles", [])
                lead = roles[0] if roles else {}
                assigned = cast.get(lead.get("character"), {})
                ref = (s["reference"] or lead.get("reference") or assigned.get("reference")
                       or p["reference"] or selected.get("reference", ""))
        body = prompt(p, s, bool(ref))
        fields = ("beat","camera","model","size","duration","seed","strength","steps","negative","anchor")
        signature = {k:s[k] for k in fields} | {"prompt":body,"ref":ref,"imported":s["imported"]}
        if s.get("fps", 24) != 24:
            signature["fps"] = s["fps"]
        if s["imported"]:
            signature = {"imported":s["imported"],"duration":s["duration"]}
            if s.get("clip_in"):
                signature["clip_in"] = s["clip_in"]
        if not s["imported"] and s["model"] in MLX_MODELS:
            if s.get("end_reference"):
                signature["end_reference"] = s["end_reference"]
            if s.get("clean_reference") and (ref or s.get("end_reference")):
                signature["clean_reference"] = True
        if s.get("lip_sync"):
            speaker = cast.get(s.get("speaker"), {})
            signature["lip_sync"] = {
                "line": s["dialogue"], "speaker": s.get("speaker"),
                "voice": s.get("voice_override") or speaker.get("voice", "Alex"),
            }
        take = voice_take(s, cast, approved=True)
        if take:
            signature["voice_take"] = take["asset"]
        elif s.get("audio_input"):
            signature["unapproved_audio"] = s["audio_input"]
        key = sha256(json.dumps(signature, sort_keys=True).encode()).hexdigest()
        available = [v for v in reversed(s["versions"]) if v["key"] == key and
                     (CLIPS / (v["id"] + ".mp4")).is_file()]
        selected_version = s.get("take")
        latest = next((v for v in available if v["id"] == selected_version), None)
        if latest is None and available:
            latest = available[0]
        if latest and s.get("lip_sync") and not (CLIPS / (latest["id"] + "-speech.wav")).is_file():
            latest = None
        if s["anchor"] == "previous" and not s["imported"] and not prev:
            latest = None
        known.append((ref, key, latest, body))
    return known


def view(p):
    cast = characters()
    shots = []
    for s, (r, key, v, prompt_text) in zip(p["scenes"], resolve(p,len(p["scenes"])-1)):
        settings = {}
        if not s["imported"]:
            try:
                params = parameters(s)
                settings = {k:params[k] for k in ("width", "height", "frames", "fps")}
            except ValueError as exc:
                settings = {"error":str(exc)}
        shots.append({"reference":r, "version":v, "prompt":prompt_text, "voice":voice_take(s, cast), "settings":settings,
                      "compatible":[item["id"] for item in s["versions"] if v and item["key"] == key
                                    and (CLIPS / (item["id"] + ".mp4")).is_file()]})
    return p | {"shots":shots}
