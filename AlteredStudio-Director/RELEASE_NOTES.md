# Altered Studio 2.0 update

Close the existing launcher. Open **Apply_Altered_Studio_Update.command** from the extracted update folder, choose your existing **AlteredStudio-2** folder, and reopen **Launch.command** from that existing folder. The updater backs up the app files it replaces. Projects, clips, character images, model weights, and Python environments remain in their current folders. The included full application can also be launched as a new copy using START_HERE.md.

## Wide concert shots and detail

- Keep your existing framing. The native 576 × 1024 and 640 × 1152 choices let you allocate more generated pixels to distant faces. These sit within the existing pixel-frame memory guard, so they fit shorter shots. At 24 fps the two new presets fit about 1.7 s and 1.4 s respectively.
- Run **Install_Detail_Model.command** once to unlock **Neural detail enhancement** under **Final export**. It runs the OpenCV FSRCNN ×2 model locally on the CPU. It offers modest edge reconstruction without changing the framing or shot length, and works on clips you already rendered. The test on the concert screenshot showed a subtle difference. Small faces that never had clear eyes or mouth detail will still lack those specifics.
- To try both more motion and more detail without regenerating at a larger native size, keep your current native resolution, export at 1080 × 1920, and enable the optional detail pass. Use the original and enhanced previews to decide which you prefer.

## Longer shots and batch rendering

- The 97-frame limit has been raised to 145, or just over 6 seconds at 24 fps, for settings that fit the existing pixel-frame guard. Draft and Balanced can request six seconds. Higher native resolutions still need shorter shots. Long model runs and the two new maximum resolutions on 16 GB Apple Silicon still need testing.
- **Generate all scenes** runs pending or stale shots sequentially. It keeps existing renders and saves each completed scene. If a scene fails, fix its settings and rerun the batch to resume. Review the new clips before approving them for export.

## Character images and spoken dialogue

- Save up to eight images per character, then use **Cast and spoken dialogue** in a shot to assign up to four characters and describe what each does and where they stand. Pick a reference angle for the first character. A shot-specific group image can anchor the whole cast. The model receives one starting image, plus the written roles of every other character.
- Select a voice in the character library, then select that character as the shot’s speaker and enter a line. Export speaks the line locally with macOS text-to-speech and lowers music under the dialogue. Each shot can have one spoken line. A line that cannot fit with modest time compression gives an actionable error. Install the selected voice in macOS Accessibility settings if needed.
- To generate mouth motion, choose **LTX 2.3 MLX** for the shot, assign a speaker, enter a line, and check **Generate mouth motion from this line** under **Cast and spoken dialogue**. Render again. The app uses the voice recording to generate new video from the starting image and plays that exact recording in the preview and final export. Editing the line or changing its selected speaker requires a new render.
- The existing **Install_Quality_Model.command** provides the local MLX engine and weights. Lip sync uses its experimental distilled audio-to-video path. Test a short line with one visible, unmasked mouth before trying a wide or multi-person shot. It works on newly generated shots. An imported clip can still use speech overlay.
- Linux verification exercised real dialogue synthesis, audio muxing, reuse in export, and invalidation when the line changes, with a fixture standing in for the MLX video renderer. Actual visual lip sync and 16 GB memory fit require testing on the M3.

## Testing and rollback

The Linux test exercised saved character references and roles, batch completion and skipping previously rendered clips, actual neural upscaling, generated local speech, captions, and an H.264 export containing audio. Linux uses FFmpeg Flite for speech; the macOS voice path, Mac installation, and extended AI generation were not exercised here. The 2.0 version keeps the earlier LTX fallback.

If you need to roll back, close the launcher and copy the backup's original files back into the same folder. Project records may contain the new optional fields, so keep a copy of studio-data for archival rollback.
