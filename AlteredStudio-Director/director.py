"""Audio approvals, timing checks and offline shot handoffs."""
import array
import json
from pathlib import Path
import sys
import wave
from zipfile import ZipFile, ZIP_DEFLATED

import app
import storyboard as board
import video


def scene_for(p, sid):
    for index, item in enumerate(p["scenes"]):
        if item["id"] == sid:
            return index, item
    raise ValueError("Shot does not exist.")


def seconds(scene):
    if scene["imported"]:
        return round(scene["duration"]*24)/24
    settings = board.parameters(scene)
    return settings["frames"]/settings["fps"]


def voice_requested(scene):
    return bool(scene.get("dialogue") or scene.get("audio_input"))


def require_voice(p, sid=None):
    cast = board.characters()
    for i,s in enumerate(p["scenes"],1):
        if sid is not None and s["id"] != sid:
            continue
        if voice_requested(s) and not board.voice_take(s,cast,approved=True):
            raise ValueError(f"Shot {i} needs an approved voice. Prepare it and listen before rendering or exporting.")


def speech_window(path):
    with wave.open(str(path),"rb") as f:
        rate=f.getframerate()
        samples=array.array("h", f.readframes(f.getnframes()))
    if sys.byteorder != "little":
        samples.byteswap()
    stride=rate//50
    peaks=[max(map(abs,samples[i:i+stride]),default=0) for i in range(0,len(samples),stride)]
    peak=max(peaks,default=0)
    if peak < 80:
        raise ValueError("The selected voice audio is silent.")
    active=[i for i,value in enumerate(peaks) if value>=max(70,peak*.045)]
    return round(active[0]/50,3), round(min(len(samples)/rate,(active[-1]+1)/50),3)


def prepare_voice(p, data, work, report):
    import dialogue

    _,s=scene_for(p,data["scene"])
    if not voice_requested(s):
        raise ValueError("Enter a line or upload a voice recording first.")
    length=seconds(s)
    cast=board.characters()
    report("Preparing the exact dialogue track")
    result=work/"voice.wav"
    offset = s.get("voice_at", 0)
    stop = s.get("voice_stop", 0)
    window = min(stop or length, length) - offset
    if window <= 0:
        raise ValueError("Dialogue start must be before the end of the rendered shot.")
    source = work/"selected.wav"
    if s.get("audio_input"):
        selected=source
        start=s.get("audio_in",0)
        end=s.get("audio_end",0)
        if end and end-start > window+.025:
            raise ValueError("The selected recording is longer than the shot. Adjust Audio out or extend the shot.")
        trim=min(window+.35,end-start) if end else window+.35
        video.ffmpeg("-ss",start,"-i",board.ASSETS/s["audio_input"],"-vn","-t",trim,
                     "-ar",48000,"-ac",1,"-c:a","pcm_s16le",selected)
        with wave.open(str(selected),"rb") as f:
            source_length=f.getnframes()/f.getframerate()
        if source_length>window+.025:
            raise ValueError("The recording is longer than this shot. Set Audio out to trim it or extend the shot.")
    else:
        voice=dialogue.track(work,[s],[window],cast)
        voice.replace(source)
    _, active_end = speech_window(source)
    fade = min(s.get("voice_fade", 0), active_end)
    filters = [f"volume={s.get('voice_gain', 1)}"]
    if fade:
        filters.append(f"afade=t=out:st={active_end-fade:.6f}:d={fade:.6f}")
    filters.extend((f"adelay={round(offset*48000)}S:all=1", "apad"))
    video.ffmpeg("-i",source,"-af",",".join(filters),"-t",length,"-ar",48000,
                 "-ac",1,"-c:a","pcm_s16le",result)
    begin,end=speech_window(result)
    name=board.uid()+".wav"
    result.replace(board.ASSETS/name)
    s["voice_take"]={"asset":name,"key":board.voice_key(s,cast),"approved":False,
                     "in":begin,"out":end,"seconds":length,"source":"recording" if s.get("audio_input") else "synthetic"}
    s["approved"]=""
    board.commit(p)
    return {"project":board.view(p)}


def prepare_missing_voices(p, data, work, report):
    import tempfile

    made = 0
    for i, scene in enumerate(p["scenes"], 1):
        if not voice_requested(scene) or board.voice_take(scene, board.characters()):
            continue
        report(f"Preparing the voice for shot {i}")
        try:
            with tempfile.TemporaryDirectory(dir=work) as directory:
                prepare_voice(p, {"scene":scene["id"]}, Path(directory), lambda _: None)
            made += 1
        except (RuntimeError, ValueError, OSError) as exc:
            return {"project":board.view(p),"notice":f"Shot {i} stopped. Earlier voices were saved. {exc}"}
    return {"project":board.view(p),"notice":f"Prepared {made} new voice takes. Listen and approve them individually."}


def handoff(p,data,work,report):
    index,s=scene_for(p,data["scene"])
    require_voice(p,s["id"])
    ref,_,_,prompt=board.resolve(p,index)[index]
    ref = ref or s["reference"]
    take=board.voice_take(s,board.characters(),approved=True)
    name=board.uid()+".zip"
    destination=board.ROOT/"exports"/name
    report("Packaging shot inputs locally")
    with ZipFile(work/name,"w",ZIP_DEFLATED) as out:
        manifest={"shot":index+1,"title":p["title"],"seconds":seconds(s),"aspect_ratio":"9:16",
                  "prompt":prompt,"line":s["dialogue"],
                  "speaker":board.characters().get(s.get("speaker"),{}).get("name",""),
                  "files":{}}
        def include(logical, path):
            part=logical+path.suffix
            out.write(path,part)
            manifest["files"][logical]=part
        if take:
            include("approved-dialogue",board.ASSETS/take["asset"])
            manifest["speech_window"]=[take["in"],take["out"]]
        if ref.startswith("clip:"):
            include("starting-frame",board.CLIPS/(ref[5:]+".png"))
        elif ref:
            include("starting-frame",board.ASSETS/ref)
        if s.get("end_reference"):
            include("ending-frame",board.ASSETS/s["end_reference"])
        if s.get("performance"):
            include("driving-performance",board.ASSETS/s["performance"])
        out.writestr("shot.json",json.dumps(manifest,indent=2,ensure_ascii=False))
        out.writestr("READ_FIRST.txt",
            "This bundle stays on your computer. Use the approved WAV as the exact voice track in your renderer. "
            "If using performance transfer, use the source performance for motion and record/retarget its timing "
            "to the approved track. Import the resulting MP4 into the same shot in Altered Studio. "
            "Check synchronization before approval; the manifest does not replace face selection in the renderer.")
    (work/name).replace(destination)
    return {"download":"/studio/export/"+name,"project":board.view(p)}


def write_captions(path,p,lengths):
    entries=[]
    at=0.0
    cast=board.characters()
    for scene,length in zip(p["scenes"],lengths):
        text=scene.get("caption") or scene.get("dialogue")
        take=board.voice_take(scene,cast,approved=True)
        if text:
            begin=take["in"] if take else 0
            end=min(length,take["out"]+.15) if take else length
            if end>begin:
                entries.append(f"{len(entries)+1}\n{video.timecode(at+begin)} --> {video.timecode(at+end)}\n{text}\n")
        at+=length
    if entries:
        path.write_text("\n".join(entries),encoding="utf-8")


SAMPLE_SHOTS = (
    ("Mira", "You kept the spare key?",
     "Mira raises the brass key a few centimeters, searching Cal's expression off camera. She asks in disbelief, then holds her gaze."),
    ("Cal", "I hoped you'd come back.",
     "Cal looks toward Mira off camera. His eyes drop briefly, then he answers softly with a small, tentative smile."),
    ("", "",
     "Cal's hand slowly slides the brass key back toward Mira across the wooden counter and stops beside an unmarked envelope. Tight insert, no faces."),
    ("Mira", "I didn't come back for the shop.",
     "Mira looks up at Cal off camera. Her shoulders settle and she speaks quietly, holding the look as the words land."),
    ("Cal", "Then why are you here?",
     "Cal shifts his eyes toward Mira off camera and asks the question. His hands stay folded against the counter."),
    ("Mira", "Because you never asked me to stay.",
     "Mira holds the key against her raincoat. A faint smile fades as she answers, keeping her eyes on Cal off camera."),
)


def sample():
    import shutil
    from uuid import NAMESPACE_URL, uuid5

    folder = app.ROOT / "director-sample"
    if not all((folder / f"shot-{i}.jpg").is_file() for i in range(1, 7)):
        raise ValueError("The example images are missing from this installation.")
    namespace = "Altered Studio Director/The Spare Key/"
    def stable(label):
        return uuid5(NAMESPACE_URL, namespace + label).hex

    pid = stable("project")
    if board.project_path(pid).exists():
        return board.get(pid)
    refs = []
    for i in range(1, 7):
        name = stable(f"still/{i}") + ".jpg"
        shutil.copyfile(folder / f"shot-{i}.jpg", board.ASSETS / name)
        refs.append(name)
    cast = board.characters()
    speakers = {}
    for name, description, wardrobe, voice, indexes in (
        ("Mira", "Adult green pear character, mottled skin, expressive brown eyes, single leaf on short stem",
         "Cobalt waterproof raincoat over dark gray sweater, brown shoulder strap", "Samantha", [0, 3, 5]),
        ("Cal", "Adult orange character, dimpled orange peel, expressive brown eyes, no headwear",
         "Off-white rolled-sleeve shirt with a charcoal apron", "Alex", [1, 4]),
    ):
        cid = stable(name)
        speakers[name] = cid
        if cid not in cast:
            references = [refs[i] for i in indexes]
            cast[cid] = {"id":cid, "name":name, "appearance":description, "clothing":wardrobe,
                         "voice":voice, "reference":references[0], "references":references}
    board.write(board.CHARACTERS, cast)
    scenes = []
    for index, (name, line, action) in enumerate(SAMPLE_SHOTS):
        s = board.empty_scene(action, "macro" if index == 2 else "locked")
        s.update(id=stable(f"shot/{index}"), duration=3 if index == 2 else 4, seed=48190+index,
                 model="mlx", clean_reference=True, reference=refs[index], dialogue=line,
                 speaker=speakers.get(name, ""), lip_sync=bool(line),
                 roles=[{"character":speakers[name],"reference":refs[index],"action":""}] if name else [])
        scenes.append(s)
    project = {
        "id":pid,"rev":0,"title":"The Spare Key",
        "story":"After closing, Mira finds the key to a shop she once left. Cal wants to know what brought her back.",
        "subject":"A quiet reunion between two adult fruit-headed shopkeepers.",
        "wardrobe":"Match each character's still exactly.",
        "environment":"An old corner shop after closing, rain running down the front glass, worn wooden counter.",
        "lighting":"Cool blue window light and a low warm lamp, restrained shadows.",
        "look":"Photoreal textures, subtle expressions, shallow depth of field, locked vertical camera.",
        "character":"","reference":"","music":"","scenes":scenes
    }
    board.write(board.project_path(pid), project)
    return project
