"""Generate and place local dialogue without modifying the source clips."""
import platform
import subprocess
import wave

import video
import voice_synth


def track(work, scenes, durations, cast, rendered=None):
    if not any(scene.get("dialogue") for scene in scenes) and not any(rendered or []):
        return None
    parts = []
    for i, (scene, seconds) in enumerate(zip(scenes, durations)):
        sentence = scene.get("dialogue", "")
        part = work / f"voice-{i}.wav"
        if rendered and rendered[i]:
            video.ffmpeg("-i",rendered[i],"-af","apad","-t",seconds,part)
        elif not sentence:
            video.ffmpeg("-f","lavfi","-i","anullsrc=r=48000:cl=mono","-t",seconds,part)
        else:
            voice = scene.get("voice_override") or cast.get(scene.get("speaker"), {}).get("voice", "Alex")
            line = work / "dialogue.txt"
            line.write_text(sentence, encoding="utf-8")
            raw = work / "line.wav"
            if voice in voice_synth.AI_VOICES:
                native = work / "kokoro.wav"
                voice_synth.synthesize(line,voice,native)
                video.ffmpeg("-i",native,"-ar",48000,"-ac",1,"-c:a","pcm_s16le",raw)
            elif platform.system() == "Darwin":
                native = work / "line.aiff"
                result = subprocess.run(["/usr/bin/say","-v",voice,"-f",str(line),"-o",str(native)],
                                        capture_output=True, text=True, timeout=60)
                if result.returncode:
                    raise ValueError(f"Shot {i+1} could not use the {voice} voice. "
                                     "Choose an installed macOS voice in the character library.")
                video.ffmpeg("-i",native,"-ar",48000,"-ac",1,"-c:a","pcm_s16le",raw)
            else:
                fallback = {"Alex":"kal","Samantha":"slt","Daniel":"awb","Karen":"rms"}
                video.ffmpeg("-f","lavfi","-i",f"flite=textfile=dialogue.txt:voice={fallback[voice]}",
                             "-ar",48000,"-ac",1,"-c:a","pcm_s16le",raw, cwd=work)
            with wave.open(str(raw), "rb") as handle:
                duration = handle.getnframes() / handle.getframerate()
            rate = max(1, duration / seconds)
            if rate > 1.35:
                raise ValueError(f"Shot {i+1} dialogue needs more time. Shorten the line or extend the shot.")
            video.ffmpeg("-i",raw,"-af",f"atempo={rate:.6f},apad","-t",seconds,part)
        parts.append(part)
    listing = work / "voices.txt"
    listing.write_text("".join(f"file '{p.name}'\n" for p in parts))
    result = work / "dialogue.wav"
    video.ffmpeg("-f","concat","-safe","1","-i",listing,"-c:a","pcm_s16le",result)
    return result
