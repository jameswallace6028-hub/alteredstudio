# Altered Studio Director · Handoff

## Delivered

- Voice-first Director editor at `/director`, Classic at `/`, legacy at `/legacy`.
- Original six-shot example, The Spare Key, with image references from an original contact sheet, four-second speaking turns and one three-second insert.
- Reusable cast reference sets, per-shot speaker and blocking, and independent voice and picture approvals.
- Local Kokoro or system voices, uploaded recordings, source trim, waveform-based speech windows, sequential missing-voice preparation, and captions timed to each accepted voice.
- Approved WAV supplied to LTX audio-to-video and archived with the take. Existing render routing, end-image conditioning, first-frame capture, and low-memory settings retained.
- Single-job rendering, missing-shot batch, take selection, optical detail warning, beginning/end review shortcuts, video import, and shot package with a local handoff manifest.
- 720p or 1080p 9:16 stitch with optional music and separate SRT, through the standard FFmpeg pipeline.
- In-place updater with backup of prior app files and project records. Model weights and existing projects are read in place.

## Install and start

Existing macOS setup: quit the launcher, apply `Apply_Altered_Studio_Update.command`, run `Launch.command`. Optional AI voice setup: `Install_Voices.command`. For a fresh installation use `Setup.command` then `Install_Quality_Model.command`. See READ_FIRST.md.

For isolated developer runs with Python and FFmpeg available, run:
```bash
ALTERED_STUDIO_DATA="$(mktemp -d)" ALTERED_STUDIO_PORT=8192 python3 studio.py
```
Open `http://127.0.0.1:8192/director`. Optional development override `ALTERED_KOKORO_ROOT` points to the isolated voice environment and weights. Actual MLX needs Apple Silicon and the pinned runtime and weights.

## Tests on Linux workspace

- Python compilation, shell syntax, and inline JavaScript syntax.
- Chromium end-to-end sample creation, reference display, real Kokoro generation through the API, WAV playback and approval, moving MP4 import, seeking the ending, picture approval and save/reload.
- FFmpeg and API integration for short-source error, imported clip render, late-start uploaded audio and trim rejection, exact WAV in the package, sequential render, regeneration/take restore, approval, and an eight-second 1080 × 1920 H.264/AAC MP4 with matching SRT. The exported file was decoded successfully.
- Kokoro int8 v1.0 produced speech at 24 kHz using real weights. Installer validates both downloads by SHA-256 and runs its own voice smoke test.
- A controlled renderer verified the real LTX invocation includes the approved speech bytes, clean first-frame conditioning, low-memory flags, speaker directive and desired length. The substituted renderer generated a moving test pattern to confirm the mux and archive path. This exercises software integration, not neural generation on Metal.
- Browser regression found a default-number canonicalization bug in audio approval. Fixed in `voice_key` and verified that importing a clip with unchanged timing preserves its approved voice.

## Open benchmarks and known limitations

- Native LTX generation, sharpness over time, lip synchronization, and thermal/memory behavior need a hardware run on the user's 16 GB M3 Air. Start with Shot 1 using standard MLX, 4 seconds, Balanced, then record visual and timing results. If it fails for memory, start at 2 seconds and Draft. Test Q8 only after establishing a standard benchmark.
- The short sample includes reference stills and dialogue. It intentionally has no pre-rendered model-generated video.
- Native speech-driven mode generates from the supplied still and WAV. Two simultaneous visible speakers and reliable gesture retargeting remain future render-engine work. Optional driving performance is packaged for handoff. Singing needs isolated vocals aligned to the instrumental.
- The edge check measures full-frame edge contrast. It can be affected by a deliberate focus shift, and cannot certify a face or lip sync.
- The voice list is installable and offline, with six preset English voices. Emotional performance is best controlled through recordings. Word-level captions and phoneme scoring are not implemented.
- `studio.py` owns the local routes, `storyboard.py` owns records and dependency signatures, `director.py` owns voice approvals and offline handoff, `voice_synth.py` runs Kokoro, and `studio_models.py` owns the generation adapter. Future engines can accept the same shot-package inputs without replacing the project format.
