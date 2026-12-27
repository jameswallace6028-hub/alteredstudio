# Research behind Altered Studio Director

## Creator formats and production choices

| Reference | Evidence | Design choice |
| --- | --- | --- |
| Dreadtales | The publicly indexed story material shows extended dialogue scenes built from successive turns. Direct TikTok playback was unavailable during research, so exact lip-sync accuracy and the creator's tools remain unverified. [TikTok profile](https://www.tiktok.com/@dreadtales88) | One audio file and one designated speaker per shot. Approve the read before running the picture model. Start the benchmark with a two-person exchange cut between close-ups. |
| Ian Frost and Wilder Reed | Concert references emphasize a recognizable performer, a clear look, and changes in shot scale. The stage screenshots provided for this project show the degree of facial and clothing detail expected. [Ian Frost](https://www.tiktok.com/@ianfrost.music) · [Wilder Reed](https://www.tiktok.com/@wilderreedmusic) | Save the wardrobe and multiple angles per recurring performer, then choose a composed starting image for each shot. In a singing shot, use isolated vocals for the face and mix the instrumental in the edit. |
| Simon Claw | The public account and searchable compilations show a recurring character and episodic narrative. The original production stack is unverified. [TikTok profile](https://www.tiktok.com/@simonclaw_) | Store cast references across projects and let a scene keep approved takes, even while adjacent scenes are revised. |
| Fruit Paternity Court | The creator told WIRED that he used video generators including Veo, Kling, or Sora, and provided an example that specifies character shape, clothing, framing, and lighting. [WIRED interview](https://www.wired.com/story/theres-something-very-dark-about-a-lot-of-those-viral-ai-fruit-videos/) | Keep the cast's physical description and attached images in the project, with one physical beat per shot. Use an original sample to test the production workflow. |
| Runway's multi-character guide | Its documented process records speakers separately, isolates the face that should perform, and composes the performances over a common scene. [Runway guide](https://help.runwayml.com/hc/en-us/articles/41748090660499-Creating-Multi-Character-Dialogues-with-Act-Two) | Ship audio approval, shot-level speaker selection, a stable frame or reference per angle, and offline shot handoff. The local engine generates a fresh audio-conditioned clip. |
| Creator walkthroughs | The public descriptions for Runway's *Game of Horse* making-of and Jack Vs. AI's microdrama walk through voice, cast, shot preparation, and editing. Independent verification of private settings was unavailable. [Game of Horse](https://www.youtube.com/watch?v=swx780Vy_OQ) · [Jack Vs. AI](https://www.youtube.com/watch?v=h8MoApF3TaU) | Design the workspace around the smallest unit the editor can revise: one line, one face, one usable take. |

## Model choices for the 16 GB M3 Air

| Approach | Fit |
| --- | --- |
| LTX 2.3 MLX Q4 | Default local option. The pinned CLI supports distilled audio-to-video, reference images, and low-memory weight streaming. The upstream maintainer lists Q4 as the entry 16 GB tier. Native dimensions and frame counts are conservatively capped here. [Apple Silicon port](https://github.com/dgrauet/ltx-2-mlx) · [LTX 2.3 model card](https://huggingface.co/Lightricks/LTX-2.3) |
| LTX 2.3 MLX Q8 | Optional comparison for the same frame, voice, and seed. The upstream model lists 16 GB with streaming for Q8, though exact peak memory and runtime remain dependent on the shot. [Model and RAM table](https://github.com/dgrauet/ltx-2-mlx#pre-converted-weights) |
| Wan 2.2 S2V-14B | Worth evaluating on different hardware. The official example calls for at least 80 GB of GPU VRAM. It supports pose and audio inputs, which would be valuable for singing or a performed gesture. [Wan model card](https://huggingface.co/Wan-AI/Wan2.2-S2V-14B) |
| LTX 2.5 MLX | Revisit after an actual hardware benchmark. The conversion's smallest published pack is substantially larger than the 2.3 Q4 pack, and the maintainer describes reduced quality at four bits. [Apple Silicon port](https://github.com/dgrauet/ltx-2-mlx) |
| Kokoro ONNX | Small, CPU-based, offline voice model after installation. The model and six voices are optional. The upstream weights are Apache 2.0 and the wrapper is MIT. [Kokoro ONNX](https://github.com/thewh1teagle/kokoro-onnx) |

LTX 2.3 weights use the [LTX 2 Community License](https://huggingface.co/Lightricks/LTX-2.3/blob/main/LICENSE), with separate terms from the runtime code. Check the exact checkpoints and submitted audio before commercial publication.

## Publication quality benchmark

Render Shot 1 once at standard MLX Balanced. On the next pass evaluate Shot 1 and Shot 2 together. Check whether the voices feel like a conversation, the close-up stays sharp through the final second, the same character is recognizable when they return, and mouth motion aligns with the approved line. Record wall time, seconds rendered, and the Activity Monitor Memory Pressure color. Compare Higher Precision only with these exact inputs fixed. Review a 1080p export at phone size and fullscreen. A good 23-second edit is feasible to attempt locally, while provider-level face motion and full-body action remain open benchmarks.
