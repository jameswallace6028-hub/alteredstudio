# Altered Studio 2.0

The storyboard is a separate installation. Your working version 1 folder is the rollback. This download neither needs nor includes a copy of your Mac’s private project files. Keep both folders.

## Open 2.0 on your M3

1. Close the original Altered Studio launcher to free unified memory.
2. Extract **Altered-Studio-2.0.zip** beside the original AlteredStudio folder. If version 1 lives somewhere else or has a different name, open **Connect_Existing_Install.command** and select that folder. Version 2 can reuse its Python and model weights. It sends ComfyUI temporary frames, input and output files into the version 2 folder.
3. Open **Launch.command** in **AlteredStudio-2**. The browser opens `127.0.0.1:8192`. If Finder blocks a local shell launcher, type `bash ` into Terminal, drag in the launcher, and press Return. Leave the launcher open while working.
4. To roll back, close the 2.0 launcher and open **Launch.command in the original folder**. The original app on port 8190 and its projects/exports are separate. A standalone install on a new Mac can use **Setup.command** instead of linking version 1.

## Make a coherent two-shot video

1. Give the project a title. Under **Story and visual direction**, describe the subject, clothes or props, location, lighting, and visual style. These details carry into each scene prompt.
2. Save a single clear reference image with your character in the **Character library**, then select the character as **Cast member**. Or attach a **Project starting image** for a prop or setting. Character records persist across projects. Saving an edit creates a new version of the character, so existing projects retain their original references.
3. Write one visible action per line and click **Build shot list**. Edit the action and camera for each shot. The built-in planner formats and splits your text. The optional Ollama planner can write new beats locally. If you already have Ollama installed, run `ollama pull qwen2.5:3b`, make sure Ollama is running, and check **Use local Ollama planner**. You can inspect the actual prompt sent to the model under **Advanced controls and references** after saving.
4. For shot 1, use **Shot, project or cast reference**. The lookup order is shot image, project image, cast image, then text. For shot 2, use **Previous shot’s last frame** and keep the camera locked or make a small movement. For a hard scene cut, use the saved character reference again. Starting-frame conditioning can still drift, particularly with long or complex motion.
5. On your first run, select **LTX-Video 2B**, **Draft**, and **1 second**. Once it works, try **Balanced** at **2 seconds** with the same seed and reference. Render, review, approve, and then export. To adjust a shot, edit it and regenerate. Changing the prior shot or reordering a continuation makes affected previews stale until you rerender. Previous clips remain visible in render history.
6. Use **Export approved shots** to stitch the current clips. Per-shot durations are rounded to the model’s valid frame grid. The film runs for the sum of the chosen clips rather than holding the last frame to reach 15, 30 or 60 seconds. For a 15-second video, plan multiple shots whose actual runtimes add up to 15 seconds. The original fixed-runtime editor is available under **Classic editor**.

Only one render runs at a time. Files persist inside **studio-data**. Copy that folder to back up projects, characters, source media, clips and exports. The model controls offer deterministic seeds, reference strength, camera instructions, native resolution, scene duration, and native 16/24 fps for LTX 2B. MLX sticks to 24 fps for this release. Negative prompting is experimental and uses additional guidance. Leave it blank for an initial comparison.

## Optional local models

- **Install_Quality_Model.command** installs LTX 2.3 MLX Q4 with a pinned runtime, the distilled 1.1 transformer, a neural spatial upsampler, and a separate Gemma text encoder. Allow roughly **28.5 GB** of model downloads and additional temporary disk space. It runs locally in low-memory block-streaming mode, with audio generation skipped for this workflow. After setup, refresh the studio and select **LTX 2.3 MLX**. Try Draft at 1 second, then Balanced at 2 seconds before increasing resolution. Larger shots can run out of memory or take much longer on a fanless MacBook Air.
- **Install_Still_Model.command** installs MFLUX and Z-Image Turbo Q4, about **6 GB** of weights. After a refresh, **Generate reference still** saves an image to the shot. Preview it before animation. Use the same image across shots when identity matters. This is text-driven still generation. It does not edit an existing portrait or copy the pixel identity of an attached character.
- **Setup_Captions.command** enables offline English speech captions from the project soundtrack. Scene captions work without this download. Music, cut cues, and SRT files are supported.
- For 1080 × 1920 export, FFmpeg scales the native material. The optional optical-flow smoothing creates intermediate frames and can distort hands or fast motion. Preview it before posting. The optional MLX model has its own learned latent upsampling stage during generation.

## Why these models

| Model or tool | Decision |
| --- | --- |
| [LTX-Video 2B distilled](https://github.com/Lightricks/LTX-Video) | Kept as the known working fallback. More native pixels may help, but the model still has identity and motion limits. |
| [LTX 2.3 MLX](https://github.com/dgrauet/ltx-2-mlx) | Added as the stronger quality option. Q4 and streamed blocks make a 16 GB test plausible. The exact MacBook Air speed, peak memory, and quality improvement are unmeasured. The LTX community weights have their own license conditions. |
| [Wan2.2 TI2V-5B](https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B) | Apache-licensed alternative with 720p text/image generation. The FP16 graph has a larger memory footprint and MLX ports may still use a large UMT5 encoder. Keep it for a later measured Q4 comparison. |
| [LTX 2.5](https://huggingface.co/Lightricks/LTX-2.5) | The available Q4 packaging and memory profile are a poor fit for this 16 GB laptop. |
| [Z-Image Turbo Q4](https://huggingface.co/mflux-community/z-image-turbo-mflux-q4) | Optional 4-bit still generation for a stronger starting frame. Check the upstream model and runtime license terms before commercial work. |
| [RIFE](https://github.com/nihui/rife-ncnn-vulkan) and [Real-ESRGAN](https://github.com/yetidevworks/Real-ESRGAN-ncnn-vulkan) | Investigated as future enhancement backends. Optical flow and the MLX model's built-in latent upsampler keep the current install simpler. A separate neural interpolation/export enhancer was not integrated. |

**Continuity-test.mp4** shows the two linked shots. **Balanced-test.mp4** shows the separate native 320 × 576 test. See **PROGRESS.md** for the verification record and the limits of the Linux test.
